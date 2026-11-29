"""Packages the app, uploads it to the EC2 instance and runs setup.sh. Rerun for every update.

Never uploads .env, secrets, .git, .kiro, docs or deploy scripts. The server runs in DEMO mode.
Usage:  python deploy/ec2/deploy.py --host <public-ip> --key ~/.ssh/resilio-demo-key.pem [--user ec2-user]
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
EXCLUDES = (".git", ".venv", "venv", "__pycache__", ".env", ".streamlit/secrets.toml", ".kiro", "deploy", "docs")
# Only these settings are sent to the server, in a root-only env file read by the container.
RUNTIME_KEYS = ("LLM_PROVIDER", "BEDROCK_REGION", "BEDROCK_MODEL_ID", "BEDROCK_FALLBACK_MODEL_ID", "AWS_BEARER_TOKEN_BEDROCK")


def run(cmd: list[str], what: str) -> None:
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(f"{what} failed (exit {result.returncode}).")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--host", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--user", default="ec2-user")
    a = p.parse_args()
    target = f"{a.user}@{a.host}"
    ssh_opts = ["-i", a.key, "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=20"]

    pkg = Path(tempfile.gettempdir()) / "resilio.tgz"
    print("==> Packaging application")
    run(["tar", "-czf", str(pkg), *[f"--exclude={e}" for e in EXCLUDES], "-C", str(ROOT), "."], "Packaging")

    print("==> Waiting for SSH on", a.host)
    for attempt in range(20):
        if subprocess.run(["ssh", *ssh_opts, target, "true"], capture_output=True).returncode == 0:
            break
        time.sleep(10)
    else:
        sys.exit("SSH is not reachable. Check the IP, key file and that port 22 allows your IP.")

    files = [str(pkg), str(HERE / "setup.sh"), str(HERE / "nginx.conf")]
    runtime_env = Path(tempfile.gettempdir()) / "resilio.env"
    env_lines = [line.strip() for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines()
                 if (ROOT / ".env").exists() and line.split("=", 1)[0].strip() in RUNTIME_KEYS and "=" in line
                 and line.split("=", 1)[1].strip()] if (ROOT / ".env").exists() else []
    if env_lines:
        runtime_env.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
        files.append(str(runtime_env))
        print(f"==> Including runtime settings: {', '.join(l.split('=', 1)[0] for l in env_lines)} (values not shown)")
    print("==> Uploading")
    run(["scp", *ssh_opts, *files, f"{target}:/tmp/"], "Upload")
    runtime_env.unlink(missing_ok=True)
    print("==> Running setup on the instance (first run takes a few minutes)")
    run(["ssh", *ssh_opts, target, 'sed -i "s/\\r$//" /tmp/setup.sh /tmp/nginx.conf && sudo bash /tmp/setup.sh'], "Remote setup")
    pkg.unlink(missing_ok=True)
    print(f"\nDeployed: http://{a.host}")


if __name__ == "__main__":
    main()
