"""Startup safety checks (B4).

A deployed instance running on the development signing key fails *open*: it
looks healthy while anyone who has read the repo can mint a valid admin token.
Refusing to boot is the loud failure that gets noticed.
"""

import pytest

from app.core.config import DEV_JWT_SECRET, Settings

DEPLOYED = {
    "environment": "production",
    "storage_backend": "s3",
    "storage_bucket": "ticketing-attachments",
}
REAL_SECRET = "x" * 64


def test_local_development_runs_on_the_defaults():
    """Nothing here should make local development harder."""
    settings = Settings(environment="local", _env_file=None)
    settings.check_deployable()  # must not raise
    assert settings.jwt_secret == DEV_JWT_SECRET
    assert settings.storage_backend == "local"
    assert settings.is_local


@pytest.mark.parametrize("environment", ["dev", "staging", "production", "PRODUCTION"])
def test_a_deployed_instance_refuses_the_development_secret(environment):
    with pytest.raises(RuntimeError, match="development default"):
        Settings(
            **{**DEPLOYED, "environment": environment}, _env_file=None
        ).check_deployable()


def test_a_deployed_instance_refuses_a_short_secret():
    with pytest.raises(RuntimeError, match="shorter than"):
        Settings(**DEPLOYED, jwt_secret="tooshort", _env_file=None).check_deployable()


def test_a_deployed_instance_refuses_local_storage():
    """Attachments on the container filesystem vanish on restart."""
    with pytest.raises(RuntimeError, match="STORAGE_BACKEND"):
        Settings(
            **{**DEPLOYED, "storage_backend": "local"},
            jwt_secret=REAL_SECRET,
            _env_file=None,
        ).check_deployable()


def test_a_deployed_instance_refuses_cloud_storage_without_a_bucket():
    with pytest.raises(RuntimeError, match="STORAGE_BUCKET is empty"):
        Settings(
            **{**DEPLOYED, "storage_bucket": ""},
            jwt_secret=REAL_SECRET,
            _env_file=None,
        ).check_deployable()


def test_a_properly_configured_deployment_starts():
    settings = Settings(**DEPLOYED, jwt_secret=REAL_SECRET, _env_file=None)
    settings.check_deployable()  # must not raise
    assert not settings.is_local
    assert settings.jwt_secret == REAL_SECRET


def test_the_error_never_echoes_the_secret():
    """The message says what is wrong, not what the value was (S3)."""
    with pytest.raises(RuntimeError) as exc:
        Settings(
            **DEPLOYED, jwt_secret="short-but-secret-ish", _env_file=None
        ).check_deployable()
    assert "short-but-secret-ish" not in str(exc.value)


def test_every_problem_is_reported_at_once():
    """One restart should tell you everything that is wrong, not the first."""
    with pytest.raises(RuntimeError) as exc:
        Settings(
            environment="production", storage_backend="local", _env_file=None
        ).check_deployable()
    message = str(exc.value)
    assert "JWT_SECRET" in message
    assert "STORAGE_BACKEND" in message
