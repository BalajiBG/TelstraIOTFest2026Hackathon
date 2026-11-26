import streamlit as st

from siteguard.repositories import Repository, new_repository

REPO_KEY = "resilio_repo"


def get_repo() -> Repository:
    """Returns the per-session repository, rebuilding the synthetic baseline for new sessions."""
    if REPO_KEY not in st.session_state:
        st.session_state[REPO_KEY] = new_repository()
    return st.session_state[REPO_KEY]


def reset_all() -> Repository:
    st.session_state[REPO_KEY] = new_repository()
    return st.session_state[REPO_KEY]
