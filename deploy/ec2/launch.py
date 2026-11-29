"""Creates a small EC2 instance for the Resilio demo (run once). Uses the AWS CLI; standard library only.

Creates: key pair (saved to ~/.ssh), security group (HTTP 80 open, SSH 22 from your IP only), one instance.
Usage:  python deploy/ec2/launch.py --region ap-southeast-2
"""
import argparse
import json
import os
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def aws(region: str, *args: str, check: bool = True) -> str:
    result = subprocess.run(["aws", *args, "--region", region, "--output", "json"], capture_output=True, text=True)
    if check and result.returncode != 0:
        sys.exit(f"aws {' '.join(args[:2])} failed: {result.stderr.strip()[:400]}")
    return result.stdout.strip() if result.returncode == 0 else ""


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--region", default="ap-southeast-2")
    p.add_argument("--instance-type", default="t3.small")
    p.add_argument("--name", default="resilio-demo")
    p.add_argument("--key-name", default="resilio-demo-key")
    p.add_argument("--volume-gb", type=int, default=16)
    a = p.parse_args()
    r = a.region

    print("==> AWS identity:", json.loads(aws(r, "sts", "get-caller-identity"))["Arn"])
    images = json.loads(aws(r, "ec2", "describe-images", "--owners", "amazon", "--filters",
                            "Name=name,Values=al2023-ami-2023.*-kernel-6.*-x86_64", "Name=state,Values=available"))["Images"]
    if not images:
        sys.exit("No Amazon Linux 2023 image found.")
    ami = sorted(images, key=lambda i: i["CreationDate"])[-1]
    print("==> AMI:", ami["ImageId"], ami["Name"])

    key_path = Path.home() / ".ssh" / f"{a.key_name}.pem"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if not aws(r, "ec2", "describe-key-pairs", "--key-names", a.key_name, check=False):
        material = json.loads(aws(r, "ec2", "create-key-pair", "--key-name", a.key_name))["KeyMaterial"]
        key_path.write_text(material, encoding="ascii")
        os.chmod(key_path, stat.S_IREAD)
        if os.name == "nt":
            subprocess.run(["icacls", str(key_path), "/inheritance:r", "/grant:r", f"{os.environ['USERNAME']}:R"],
                           capture_output=True, check=False)
        print("==> Created key pair; private key saved to", key_path)
    elif not key_path.exists():
        sys.exit(f"Key pair {a.key_name} exists in AWS but {key_path} is missing. Use --key-name with a new name.")

    vpc = json.loads(aws(r, "ec2", "describe-vpcs", "--filters", "Name=isDefault,Values=true"))["Vpcs"]
    if not vpc:
        sys.exit("No default VPC in this region.")
    vpc_id = vpc[0]["VpcId"]
    sg_name = f"{a.name}-sg"
    groups = json.loads(aws(r, "ec2", "describe-security-groups", "--filters", f"Name=group-name,Values={sg_name}",
                            f"Name=vpc-id,Values={vpc_id}"))["SecurityGroups"]
    if groups:
        sg = groups[0]["GroupId"]
    else:
        sg = json.loads(aws(r, "ec2", "create-security-group", "--group-name", sg_name, "--vpc-id", vpc_id,
                            "--description", "Resilio demo: HTTP public, SSH from deployer IP"))["GroupId"]
        aws(r, "ec2", "authorize-security-group-ingress", "--group-id", sg, "--protocol", "tcp", "--port", "80",
            "--cidr", "0.0.0.0/0")
    my_ip = urllib.request.urlopen("https://checkip.amazonaws.com", timeout=10).read().decode().strip()
    aws(r, "ec2", "authorize-security-group-ingress", "--group-id", sg, "--protocol", "tcp", "--port", "22",
        "--cidr", f"{my_ip}/32", check=False)
    print(f"==> Security group {sg} (HTTP open, SSH from {my_ip}/32)")

    running = json.loads(aws(r, "ec2", "describe-instances", "--filters", f"Name=tag:Name,Values={a.name}",
                             "Name=instance-state-name,Values=pending,running"))["Reservations"]
    if running:
        instance_id = running[0]["Instances"][0]["InstanceId"]
        print("==> Reusing running instance", instance_id)
    else:
        out = json.loads(aws(r, "ec2", "run-instances", "--image-id", ami["ImageId"], "--instance-type", a.instance_type,
                             "--key-name", a.key_name, "--security-group-ids", sg, "--associate-public-ip-address",
                             "--block-device-mappings",
                             f"DeviceName=/dev/xvda,Ebs={{VolumeSize={a.volume_gb},VolumeType=gp3,Encrypted=true}}",
                             "--metadata-options", "HttpTokens=required,HttpEndpoint=enabled",
                             "--tag-specifications", f"ResourceType=instance,Tags=[{{Key=Name,Value={a.name}}}]"))
        instance_id = out["Instances"][0]["InstanceId"]
        print("==> Launched", instance_id, "- waiting for it to run")
        aws(r, "ec2", "wait", "instance-running", "--instance-ids", instance_id)
    ip = json.loads(aws(r, "ec2", "describe-instances", "--instance-ids", instance_id))[
        "Reservations"][0]["Instances"][0].get("PublicIpAddress", "")
    print(f"\nInstance: {instance_id}\nPublic IP: {ip}\nKey file: {key_path}")
    print(f"Next (after about 30 s): python deploy/ec2/deploy.py --host {ip} --key \"{key_path}\"")
    time.sleep(0)


if __name__ == "__main__":
    main()
