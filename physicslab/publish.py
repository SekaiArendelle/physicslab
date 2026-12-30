"""Helpers for publishing experiment objects to Physics-Lab-AR."""

import copy
import gzip
import json
import pathlib

from physicslab import errors, quantum_physics
from physicslab.celestial import CelestialExperiment
from physicslab.circuit import CircuitExperiment
from physicslab.electromagnetism import ElectromagnetismExperiment
from physicslab.enums import Category
from physicslab.web import User, _request

type _Experiment = CircuitExperiment | CelestialExperiment | ElectromagnetismExperiment


def _get_plar_version() -> int:
    version = quantum_physics.get_quantum_physics_version()
    if version is None:
        return 2411
    return int(f"{version[0]}{version[1]}{version[2]}")


def _submit_experiment(
    expe: _Experiment,
    user: User,
    category: Category | None,
    image_path: pathlib.Path | None,
) -> tuple[dict, dict]:
    if image_path is not None and (not image_path.exists() or not image_path.is_file()):
        raise FileNotFoundError(f"`{image_path}` not found")
    if not user.is_binded:
        raise PermissionError("you must register first")

    plsav = expe.as_plsav_dict()
    workspace = copy.deepcopy(plsav)
    workspace["Summary"] = None
    summary = plsav["Summary"]

    if summary["Language"] is None:
        summary["Language"] = "Chinese"
    summary["User"]["ID"] = user.user_id
    summary["User"]["Nickname"] = user.nickname
    summary["User"]["Signature"] = user.signature
    summary["User"]["Avatar"] = user.avatar
    summary["User"]["AvatarRegion"] = user.avatar_region
    summary["User"]["Decoration"] = user.decoration
    summary["User"]["Verification"] = user.verification
    summary["Version"] = _get_plar_version()

    if category is not None:
        summary["Category"] = category.value

    submit_data = {
        "Summary": summary,
        "Workspace": workspace,
    }
    if image_path is not None:
        image_size = image_path.stat().st_size
        if image_size >= 1048576:
            # Use bug of Quantum-Physics to upload image
            image_size = -image_size
        submit_data["Request"] = {
            "FileSize": image_size,
            "Extension": ".jpg",
        }

    response = _request.post_https(
        domain=user.domain,
        port=443,
        path="Contents/SubmitExperiment",
        header={
            "x-API-Token": "null" if user.token is None else user.token,
            "x-API-AuthCode": user.auth_code,
            "x-API-Version": str(summary["Version"]),
            "Accept-Encoding": "gzip",
            "Content-Type": "gzipped/json",
        },
        body=gzip.compress(json.dumps(submit_data).encode("utf-8")),
    )

    if response["Status"] == 403:
        raise PermissionError(
            "you can't submit experiment because you are not the author "
            "or experiment status(elements, tags...) is invalid"
        )
    if response["Status"] != 200:
        raise errors.ResponseFail(
            response["Status"],
            f"Physics-Lab-AR's server returned error code {response['Status']}: {response['Message']}",
        )

    # Validate response fields before they are reused in follow-up mutations.
    if category is not None and not isinstance(response["Data"]["Summary"]["ID"], str):
        raise TypeError("submission Summary.ID must be a str")
    if image_path is not None:
        token = response["Data"]["Token"]
        for field in ("Policy", "Authorization"):
            if not isinstance(token[field], str):
                raise TypeError(f"submission Token.{field} must be a str")

    return response, submit_data


def upload_experiment(
    expe: _Experiment,
    user: User,
    category: Category,
    image_path: pathlib.Path | None,
) -> dict:
    """Publish a new experiment."""
    summary_id = expe.as_plsav_dict()["Summary"]["ID"]
    if summary_id is not None:
        # TODO This branch is always false
        raise RuntimeError(
            "upload can only be used to upload a brand new experiment, "
            "try using `.update_experiment` instead"
        )

    submit_response, submit_data = _submit_experiment(expe, user, category, image_path)

    if image_path is not None:
        submit_data["Summary"]["Image"] += 1

    user.confirm_experiment(
        submit_response["Data"]["Summary"]["ID"],
        category,
        submit_data["Summary"]["Image"],
    )

    if image_path is not None:
        user.upload_image(
            submit_response["Data"]["Token"]["Policy"],
            submit_response["Data"]["Token"]["Authorization"],
            image_path,
        )

    return submit_response


def update_experiment(
    expe: _Experiment,
    user: User,
    image_path: pathlib.Path | None = None,
) -> dict:
    """Update an existing experiment."""
    summary_id = expe.as_plsav_dict()["Summary"]["ID"]
    if summary_id is None:
        raise RuntimeError(
            "update can only be used to upload an exist experiment, "
            "try using `.upload_experiment` instead"
        )

    submit_response, submit_data = _submit_experiment(expe, user, None, image_path)

    if image_path is not None:
        submit_data["Summary"]["Image"] += 1
        user.upload_image(
            submit_response["Data"]["Token"]["Policy"],
            submit_response["Data"]["Token"]["Authorization"],
            image_path,
        )

    return submit_response
