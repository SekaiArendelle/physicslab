"""Keep domain constraints and external-data validation after guard cleanup."""

import copy
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from physicslab import (
    Category,
    CircuitExperiment,
    LogicInput,
    Position,
    Rotation,
    errors,
    publish,
)
from physicslab._summary import construct_summary_from_plsav_dict
from physicslab.celestial import experiment as celestial
from physicslab.celestial.planets import Earth
from physicslab.circuit import experiment as circuit
from physicslab.circuit.elements.basic_circuit import Resistor
from physicslab.electromagnetism import experiment as electromagnetism
from physicslab.electromagnetism.elements import PositiveCharge
from physicslab.web import api, webutils


class TestRuntimeBoundaries(unittest.TestCase):
    def make_user(self):
        return api.User(
            token="test-token",
            auth_code="test-auth-code",
            is_binded=True,
            device_token=None,
            user_id="test-id",
            nickname=None,
            signature=None,
            gold=0,
            level=0,
            avatar=0,
            avatar_region=0,
            decoration=0,
            verification=None,
            statistic={},
            domain="example.test",
        )

    def test_remote_content_ids_are_checked_before_follow_up_requests(self):
        for module, loader in (
            (celestial, celestial.load_celestial_experiment_from_app),
            (circuit, circuit.load_circuit_experiment_from_app),
            (
                electromagnetism,
                electromagnetism.load_electromagnetism_experiment_from_app,
            ),
        ):
            user = self.make_user()
            with (
                self.subTest(module=module.__name__),
                mock.patch.object(
                    user, "get_summary", return_value={"Data": {"ContentID": 42}}
                ),
                mock.patch.object(api._request, "post_https") as request,
                self.assertRaises(TypeError),
            ):
                loader(user=user, content_id="summary-id", category=Category.Experiment)
            request.assert_not_called()

    def test_summary_lookup_validates_content_id_before_follow_up_request(self):
        user = self.make_user()
        with (
            mock.patch.object(
                user, "get_summary", return_value={"Data": {"ContentID": []}}
            ),
            mock.patch.object(api._request, "post_https") as request,
            self.assertRaises(TypeError),
        ):
            user.get_experiment("summary-id", Category.Experiment)
        request.assert_not_called()

    def test_submission_response_is_checked_before_follow_up_mutations(self):
        cases = [
            (False, "ID", 42, False),
            (False, "ID", 42, True),
            *[
                (updating, field, invalid, True)
                for updating in (False, True)
                for field, invalid in (
                    ("Policy", 42),
                    ("Authorization", []),
                    ("Policy", None),
                    ("Authorization", None),
                )
            ],
        ]
        with tempfile.TemporaryDirectory() as directory:
            image_path = pathlib.Path(directory) / "test.jpg"
            image_path.write_bytes(b"test image")
            for updating, field, invalid, with_image in cases:
                user = self.make_user()
                saved = CircuitExperiment("boundary test").as_plsav_dict()
                if updating:
                    saved["Summary"]["ID"] = "existing-id"
                expe = mock.create_autospec(CircuitExperiment, instance=True)
                expe.as_plsav_dict.return_value = saved
                response = {
                    "Status": 200,
                    "Data": {
                        "Summary": {"ID": "new-id"},
                        "Token": {"Policy": "policy", "Authorization": "authorization"},
                    },
                }
                target = "Summary" if field == "ID" else "Token"
                response["Data"][target][field] = invalid
                path = image_path if with_image else None
                with (
                    self.subTest(
                        updating=updating,
                        field=field,
                        invalid=invalid,
                        with_image=with_image,
                    ),
                    mock.patch.object(publish, "_get_plar_version", return_value=2411),
                    mock.patch.object(
                        api._request, "post_https", return_value=response
                    ) as request,
                    mock.patch.object(user, "confirm_experiment") as confirm,
                    mock.patch.object(user, "upload_image") as upload,
                    self.assertRaisesRegex(TypeError, f"submission .*{field}"),
                ):
                    if updating:
                        publish.update_experiment(expe, user, path)
                    else:
                        publish.upload_experiment(expe, user, Category.Experiment, path)
                request.assert_called_once()
                confirm.assert_not_called()
                upload.assert_not_called()

    def test_valid_submission_responses_allow_follow_up_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            image_path = pathlib.Path(directory) / "test.jpg"
            image_path.write_bytes(b"test image")
            for updating in (False, True):
                for with_image in (False, True):
                    user = self.make_user()
                    saved = CircuitExperiment("boundary test").as_plsav_dict()
                    if updating:
                        saved["Summary"]["ID"] = "existing-id"
                    expe = mock.create_autospec(CircuitExperiment, instance=True)
                    expe.as_plsav_dict.return_value = saved
                    data = {} if updating else {"Summary": {"ID": "new-id"}}
                    if with_image:
                        data["Token"] = {
                            "Policy": "policy",
                            "Authorization": "authorization",
                        }
                    response = {"Status": 200, "Data": data}
                    path = image_path if with_image else None
                    with (
                        self.subTest(updating=updating, with_image=with_image),
                        mock.patch.object(
                            publish, "_get_plar_version", return_value=2411
                        ),
                        mock.patch.object(
                            api._request, "post_https", return_value=response
                        ) as request,
                        mock.patch.object(user, "confirm_experiment") as confirm,
                        mock.patch.object(user, "upload_image") as upload,
                    ):
                        if updating:
                            result = publish.update_experiment(expe, user, path)
                        else:
                            result = publish.upload_experiment(
                                expe, user, Category.Experiment, path
                            )
                    self.assertIs(result, response)
                    request.assert_called_once()
                    if updating:
                        confirm.assert_not_called()
                    else:
                        confirm.assert_called_once_with(
                            "new-id", Category.Experiment, int(with_image)
                        )
                    if with_image:
                        upload.assert_called_once_with(
                            "policy", "authorization", image_path
                        )
                    else:
                        upload.assert_not_called()

    def test_summary_subject_from_external_data_is_validated(self):
        for value in (42, [], {}):
            with self.subTest(value=value), self.assertRaises(TypeError):
                construct_summary_from_plsav_dict(
                    {"Subject": value, "Description": None, "Tags": []},
                    experiment_type=0,
                    type_tag="Type-0",
                )

    def test_saved_identifiers_are_validated_at_deserialization(self):
        position = Position(0, 0, 0)
        for module, element in (
            (celestial, Earth(position)),
            (circuit, Resistor(position)),
            (electromagnetism, PositiveCharge(position)),
        ):
            saved = element.as_dict()
            saved["Identifier"] = 42
            with self.subTest(module=module.__name__), self.assertRaises(TypeError):
                module._dict_to_element(saved)

    def test_null_saved_identifiers_still_generate_identifiers(self):
        position = Position(0, 0, 0)
        for module, element in (
            (celestial, Earth(position)),
            (circuit, Resistor(position)),
            (electromagnetism, PositiveCharge(position)),
        ):
            saved = element.as_dict()
            saved["Identifier"] = None
            with self.subTest(module=module.__name__):
                result = module._dict_to_element(saved)
                self.assertIsInstance(result.identifier, str)
                self.assertTrue(result.identifier)

    def test_saved_circuit_labels_are_validated_at_deserialization(self):
        saved = Resistor(Position(0, 0, 0)).as_dict()
        saved["Label"] = 42
        with self.assertRaises(TypeError):
            circuit._dict_to_element(saved)

    def test_saved_circuit_numeric_properties_are_validated(self):
        for element, fields in (
            (
                circuit.elements.EightBitInput(
                    Position(0, 0, 0), Rotation(0, 0, 180), 0
                ),
                ("高电平", "低电平"),
            ),
            (circuit.elements.EightBitDisplay(Position(0, 0, 0)), ("高电平", "低电平")),
            (
                circuit.elements.SimpleInstrument(
                    Position(0, 0, 0), Rotation(0, 0, 180), []
                ),
                ("额定电压", "音量"),
            ),
        ):
            for field in fields:
                saved = element.as_dict()
                saved["Properties"][field] = "not a number"
                with (
                    self.subTest(element=type(element).__name__, field=field),
                    self.assertRaises(TypeError),
                ):
                    circuit._dict_to_element(saved)

    def test_saved_logic_levels_reject_ordered_strings(self):
        for element in (
            circuit.elements.EightBitInput(Position(0, 0, 0), Rotation(0, 0, 180), 0),
            circuit.elements.EightBitDisplay(Position(0, 0, 0)),
        ):
            saved = element.as_dict()
            saved["Properties"].update({"高电平": "1", "低电平": "0"})
            with (
                self.subTest(element=type(element).__name__),
                self.assertRaises(TypeError),
            ):
                circuit._dict_to_element(saved)

    def test_legacy_circuit_subjects_are_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "legacy.plsav"
            for nested in (False, True):
                saved = CircuitExperiment("legacy boundary").as_plsav_dict()
                if nested:
                    saved["Experiment"]["Subject"] = 42
                else:
                    saved.update(saved.pop("Experiment"))
                    saved["Subject"] = 42
                saved["Summary"] = None
                path.write_text(json.dumps(saved), encoding="utf-8")
                with self.subTest(nested=nested), self.assertRaises(TypeError):
                    circuit.load_circuit_experiment_by_file_path(path)

    def test_saved_camera_distance_is_validated_at_deserialization(self):
        saved = CircuitExperiment("camera boundary").camera_save.as_dict()
        for invalid in ("far away", [], None):
            saved["Distance"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(TypeError):
                circuit._construct_camera_save(json.dumps(saved))

    def test_logic_voltage_order_remains_a_domain_constraint(self):
        with self.assertRaisesRegex(ValueError, "low_level"):
            LogicInput(Position(0, 0, 0), high_level=0, low_level=3)

    def test_avatar_value_constraints_fail_before_requests(self):
        for options in (
            {"category": "unknown"},
            {"size_category": "unknown"},
        ):
            arguments = {
                "target_id": "0" * 24,
                "index": 0,
                "category": "users",
                "size_category": "full",
            }
            arguments.update(options)
            with (
                self.subTest(options=options),
                mock.patch.object(api._request, "get_http") as request,
                self.assertRaises(ValueError),
            ):
                api.get_avatar(**arguments)
            request.assert_not_called()

    def test_avatar_iterator_constraints_fail_before_metadata_requests(self):
        user = mock.create_autospec(api.User, instance=True)
        for options in (
            {"category": "unknown"},
            {"size_category": "unknown"},
            {"max_img_index": -1},
            {"max_workers": 0},
        ):
            arguments = {"target_id": "0" * 24, "category": "User"}
            arguments.update(options)
            with self.subTest(options=options), self.assertRaises(ValueError):
                webutils.AvatarsIter(user, **arguments)
            user.get_user.assert_not_called()
            user.get_summary.assert_not_called()

    def test_malformed_remote_login_fields_are_rejected(self):
        response = {
            "Status": 200,
            "Token": "test-token",
            "AuthCode": "test-auth-code",
            "Data": {
                "DeviceToken": None,
                "Statistic": {},
                "User": {
                    "IsBinded": False,
                    "ID": "test-id",
                    "Nickname": None,
                    "Signature": None,
                    "Gold": 0,
                    "Level": 0,
                    "Avatar": 0,
                    "AvatarRegion": 0,
                    "Decoration": 0,
                    "Verification": None,
                },
            },
        }
        fields = [
            ((), "Token", 42),
            ((), "AuthCode", 42),
            (("Data",), "DeviceToken", 42),
            (("Data",), "Statistic", []),
            (("Data", "User"), "IsBinded", "no"),
            (("Data", "User"), "ID", 42),
            (("Data", "User"), "Nickname", 42),
            (("Data", "User"), "Signature", 42),
            *[
                (("Data", "User"), field, "not a number")
                for field in ("Gold", "Level", "Avatar", "AvatarRegion", "Decoration")
            ],
        ]
        for path, field, invalid in fields:
            malformed = copy.deepcopy(response)
            target = malformed
            for key in path:
                target = target[key]
            target[field] = invalid
            with (
                self.subTest(field=field),
                mock.patch.object(
                    api.quantum_physics,
                    "get_quantum_physics_version",
                    return_value=None,
                ),
                mock.patch.object(api._request, "post_https", return_value=malformed),
                self.assertRaises(TypeError),
            ):
                api.anonymous_login("example.test")

    def test_business_error_response_still_raises(self):
        with self.assertRaises(errors.ResponseFail):
            api._check_response_json({"Status": 403, "Message": "denied"})
