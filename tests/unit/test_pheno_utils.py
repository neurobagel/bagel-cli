import pandas as pd
import pytest
from pandas.testing import assert_series_equal

from bagel import dictionary_models, mappings
from bagel.exceptions import BagelValidationError
from bagel.utilities import pheno_utils


@pytest.fixture(scope="session")
def mock_config_namespaces_mapping():
    return [
        {
            "config_name": "Neurobagel",
            "namespaces": {
                "variables": [
                    {
                        "namespace_prefix": "nb",
                        "namespace_url": "http://neurobagel.org/vocab/",
                    }
                ],
                "terms": [
                    {
                        "namespace_prefix": "ncit",
                        "namespace_url": "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl#",
                    },
                    {
                        "namespace_prefix": "snomed",
                        "namespace_url": "http://purl.bioontology.org/ontology/SNOMEDCT/",
                    },
                ],
            },
        },
        {
            "config_name": "Ontario Brain Institute",
            "namespaces": {
                "variables": [
                    {
                        "namespace_prefix": "nb",
                        "namespace_url": "http://purl.bioontology.org/ontology/MEDDRA/",
                    }
                ],
                "terms": [
                    {
                        "namespace_prefix": "lnc",
                        "namespace_url": "http://purl.bioontology.org/ontology/LNC/",
                    },
                    {
                        "namespace_prefix": "medra",
                        "namespace_url": "http://purl.bioontology.org/ontology/MEDDRA/",
                    },
                ],
            },
        },
    ]


@pytest.mark.parametrize(
    "partial_data_dict, invalid_column_names",
    [
        # sex column missing Levels
        (
            {
                "participant_id": {
                    "Description": "A participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "sex": {
                    "Description": "Participant sex",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Sex", "Label": ""},
                        "VariableType": "Categorical",
                    },
                },
            },
            ["sex"],
        ),
        # age column missing Format
        (
            {
                "participant_id": {
                    "Description": "A participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age": {
                    "Description": "Participant age",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:Age",
                            "Label": "Chronological age",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            ["age"],
        ),
        # age column containing both Format and Transformation (invalid)
        (
            {
                "participant_id": {
                    "Description": "Participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age": {
                    "Description": "Participant age",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "Transformation": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            ["age"],
        ),
        # column annotations missing TermURL
        (
            {
                "participant_id": {
                    "Description": "A participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "sex": {
                    "Description": "Participant sex",
                    "Annotations": {
                        "IsAbout": {"Label": "Participant sex"},
                        "VariableType": "Categorical",
                    },
                },
            },
            ["participant_id", "sex"],
        ),
        (
            # Root object is not a dictionary
            [],
            ["Entire document"],
        ),
    ],
)
def test_schema_invalid_data_dict_raises_error(
    partial_data_dict,
    invalid_column_names,
    neurobagel_test_config,
):
    """
    Test that when an input data dictionary contains schema-invalid column annotations,
    an informative error is raised which includes the name(s) of the offending column.
    """
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.validate_data_dict(
            partial_data_dict, neurobagel_test_config
        )

    error_message = str(exc_info.value)
    assert "not a valid Neurobagel data dictionary" in error_message
    assert str(len(invalid_column_names)) in error_message
    for invalid_column_name in invalid_column_names:
        assert invalid_column_name in error_message


def test_get_columns_that_are_about_concept(test_data, load_test_json):
    """Test that matching annotated columns are returned as a list,
    and that empty list is returned if nothing matches"""
    data_dict = load_test_json(test_data / "example14.json")

    assert ["participant_id"] == pheno_utils.get_columns_about(
        data_dict, concept=mappings.NEUROBAGEL["participant"]
    )
    assert [] == pheno_utils.get_columns_about(
        data_dict, concept="does not exist concept"
    )


def test_get_columns_with_annotations():
    example = {
        "someOtherColumn": {
            "Description": "This is cool in BIDS, but not in Neurobagel"
        },
        "participant_id": {
            "Description": "A participant ID",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:ParticipantID",
                    "Label": "Unique participant identifier",
                },
                "VariableType": "Identifier",
            },
        },
    }
    result = pheno_utils.get_annotated_columns(example)[0]
    assert result[0] == "participant_id"
    assert result[1] == example["participant_id"]


def test_find_unsupported_namespaces_and_term_urls(neurobagel_test_config):
    """Test that term URLs with unsupported namespaces are correctly identified in a data dictionary."""
    data_dict = {
        "participant_id": {
            "Description": "Participant ID",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:ParticipantID",
                    "Label": "Unique participant identifier",
                },
                "VariableType": "Identifier",
            },
        },
        "group": {
            "Description": "Experimental group",
            "Levels": {"PAT": "Patient", "HC": "Healthy control"},
            "Annotations": {
                "IsAbout": {"TermURL": "nb:Diagnosis", "Label": "Diagnosis"},
                "Levels": {
                    "PAT": {
                        "TermURL": "snomed:49049000",
                        "Label": "Parkinson's disease",
                    },
                    "HC": {
                        "TermURL": "unknownvocab:1234",
                        "Label": "Healthy control",
                    },
                },
                "VariableType": "Categorical",
            },
        },
        "updrs_total": {
            "Description": "Total UPDRS scores",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:Assessment",
                    "Label": "Assessment tool",
                },
                "IsPartOf": {
                    "TermURL": "deprecatedvocab:1234",
                    "Label": "Unified Parkinson's Disease Rating Scale",
                },
                "VariableType": "Collection",
            },
        },
    }

    assert pheno_utils.find_unsupported_namespaces_and_term_urls(
        data_dict, neurobagel_test_config
    ) == (
        ["deprecatedvocab", "unknownvocab"],
        {
            "group": "unknownvocab:1234",
            "updrs_total": "deprecatedvocab:1234",
        },
    )


@pytest.mark.parametrize(
    "namespaces,deprecated_namespaces",
    [
        (["fakevocab", "unknownvocab"], []),
        (["cogatlas", "unknownvocab"], ["cogatlas"]),
        (["snomed", "cogatlas"], ["cogatlas"]),
    ],
)
def test_find_deprecated_namespaces(namespaces, deprecated_namespaces):
    """Test that vocabulary namespace prefixes deprecated by Neurobagel are correctly identified."""
    assert (
        pheno_utils.find_deprecated_namespaces(namespaces)
        == deprecated_namespaces
    )


def test_map_std_vars_to_columns(test_data, load_test_json):
    """Test that standardized variables are correctly mapped to columns."""
    data_dict = load_test_json(test_data / "example2.json")

    result = pheno_utils.map_std_vars_to_columns(data_dict)

    assert {"participant", "session", "sex"}.issubset(result.keys())
    assert ["participant_id"] == result["participant"]
    assert ["session_id"] == result["session"]
    assert ["sex"] == result["sex"]


@pytest.mark.parametrize(
    "tool, columns",
    [
        ("snomed:1234", ["tool_item1", "tool_item2"]),
        ("snomed:4321", ["other_tool_item1"]),
    ],
)
def test_map_tools_to_columns(test_data, load_test_json, tool, columns):
    data_dict = load_test_json(test_data / "example6.json")

    result = pheno_utils.map_tools_to_columns(data_dict)

    assert result[tool] == columns


@pytest.mark.parametrize(
    "example, column_list, expected_values",
    [
        ("example2", ["sex"], ["snomed:248153007"]),
        (
            "example19",
            # Example of a categorical variable that has been mapped to multiple columns
            ["primary_diag", "secondary_diag"],
            ["snomed:724761004", "snomed:370143000"],
        ),
    ],
)
def test_get_transformed_categorical_values(
    test_data, load_test_json, example, column_list, expected_values
):
    """Test that the correct transformed values are returned for a categorical variable"""
    data_dict = load_test_json(test_data / f"{example}.json")
    pheno = pd.read_csv(test_data / f"{example}.tsv", sep="\t")

    assert expected_values == pheno_utils.get_transformed_values(
        columns=column_list,
        row=pheno.iloc[0],
        data_dict=data_dict,
    )


@pytest.mark.parametrize(
    "example,expected_result",
    [
        (
            {
                "column": {
                    "Annotations": {
                        "IsAbout": {"TermURL": "something", "Label": "other"},
                        "Levels": {
                            "val1": {"TermURL": "something", "Label": "other"}
                        },
                        "VariableType": "Categorical",
                    }
                }
            },
            True,
        ),
        (
            {
                "column": {
                    "Levels": {"val1": "some description"},
                    "Annotations": {
                        "IsAbout": {"TermURL": "something", "Label": "other"},
                        "VariableType": "Categorical",
                    },
                }
            },
            False,
        ),
    ],
)
def test_detect_column_type(example, expected_result):
    result = pheno_utils.is_column_type(
        column="column",
        data_dict=example,
        variable_type=dictionary_models.CategoricalNeurobagel,
    )

    assert result is expected_result


@pytest.mark.parametrize(
    "value,column,expected",
    [
        ("test_value", "test_column", True),
        ("does not exist", "test_column", False),
        ("my_value", "empty_column", False),
    ],
)
def test_missing_values(value, column, expected):
    """Test that missing values are correctly detected"""
    test_data_dict = {
        "test_column": {"Annotations": {"MissingValues": ["test_value"]}},
        "empty_column": {"Annotations": {}},
    }

    assert (
        pheno_utils.is_missing_value(value, column, test_data_dict) is expected
    )


@pytest.mark.parametrize(
    "subject_idx, is_avail",
    [(0, True), (2, False), (4, True)],
)
def test_get_assessment_tool_availability(
    test_data, load_test_json, subject_idx, is_avail
):
    """
    Ensure that subjects who have one or more missing values in columns mapped to an assessment
    tool are correctly identified as not having this assessment tool
    """
    data_dict = load_test_json(test_data / "example6.json")
    pheno = pd.read_csv(test_data / "example6.tsv", sep="\t")
    test_columns = ["tool_item1", "tool_item2"]

    assert (
        pheno_utils.are_any_available(
            test_columns, pheno.iloc[subject_idx], data_dict
        )
        is is_avail
    )


@pytest.mark.parametrize(
    "columns, expected_indices",
    [(["participant_id"], [2]), (["session_id"], [4])],
)
def test_missing_ids_in_columns(test_data, columns, expected_indices):
    """
    When a participant or session labeled column has missing values,
    we raise and provide the list of offending row indices
    """
    pheno = pd.read_csv(
        test_data / "example11.tsv", sep="\t", keep_default_na=False, dtype=str
    )
    assert expected_indices == pheno_utils.get_rows_with_empty_strings(
        pheno, columns=columns
    )


@pytest.mark.parametrize(
    "raw_age,expected_age,value_format",
    [
        ("11.0", 11.0, "nb:FromFloat"),
        ("11", 11.0, "nb:FromInt"),
        ("11,0", 11.0, "nb:FromEuro"),
        ("90+", 90.0, "nb:FromBounded"),
        ("20Y6M", 20.5, "nb:FromISO8601"),
        ("P20Y6M", 20.5, "nb:FromISO8601"),
        ("P56Y4M", 56.33, "nb:FromISO8601"),
        ("20Y9M", 20.75, "nb:FromISO8601"),
        ("20-25", 22.5, "nb:FromRange"),
        ("20.00-25.00", 22.5, "nb:FromRange"),
        ("0", 0.0, "nb:FromInt"),  # e.g., newborns
    ],
)
def test_age_gets_converted(raw_age, expected_age, value_format):
    transformed_age = pheno_utils.transform_age(raw_age, value_format)
    assert expected_age == pytest.approx(transformed_age, 0.01)


@pytest.mark.parametrize(
    "raw_age, incorrect_format",
    [
        ("11,0", "nb:FromFloat"),
        ("11.0", "nb:FromISO8601"),
        ("20-30", "nb:FromBounded"),
        ("20", "nb:FromRange"),
        ("20-", "nb:FromRange"),
        ("-30", "nb:FromRange"),
    ],
)
def test_incorrect_age_format(raw_age, incorrect_format):
    """Given an age format that does not match the type of age value provided, returns an informative error."""
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.transform_age(raw_age, incorrect_format)

    assert (
        f"Error applying the format {incorrect_format} to the age value '{raw_age}'"
        in str(exc_info.value)
    )


def test_invalid_age_format():
    """Given an age format that is not recognized, returns an informative error."""
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.transform_age("11,0", "nb:birthyear")

    assert "unrecognized age format: nb:birthyear" in str(exc_info.value)


@pytest.mark.parametrize(
    "raw_age,value_format",
    [
        ("-5.0", "nb:FromFloat"),
        ("-10", "nb:FromInt"),
    ],
)
def test_negative_age_raises_error(raw_age, value_format):
    """Test that negative ages raise an informative error."""
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.transform_age(raw_age, value_format)

    assert "Age values must be non-negative" in str(exc_info.value)


@pytest.mark.parametrize(
    "data_dict",
    [
        {
            "participant_id": {
                "Description": "Participant ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:ParticipantID",
                        "Label": "Unique participant identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
            "age": {
                "Description": "Participant age",
                "Annotations": {
                    "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                    "Format": {
                        "TermURL": "nb:FromEuro",
                        "Label": "european decimal value",
                    },
                    "VariableType": "Continuous",
                },
            },
        },
        {
            "participant_id": {
                "Description": "Participant ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:ParticipantID",
                        "Label": "Unique participant identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
            "age": {
                "Description": "Participant age",
                "Annotations": {
                    "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                    "Transformation": {
                        "TermURL": "nb:FromEuro",
                        "Label": "european decimal value",
                    },
                    "VariableType": "Continuous",
                },
            },
        },
        {
            "participant_id": {
                "Description": "Participant ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:ParticipantID",
                        "Label": "Unique participant identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
            "age_iso8601": {
                "Description": "Participant age in ISO8601 format",
                "Annotations": {
                    "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                    "Transformation": {
                        "TermURL": "nb:FromISO8601",
                        "Label": "period of time defined according to the ISO8601 standard",
                    },
                    "VariableType": "Continuous",
                },
            },
            "age": {
                "Description": "Age in years",
                "Annotations": {
                    "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                    "Transformation": {
                        "TermURL": "nb:FromFloat",
                        "Label": "float value",
                    },
                    "VariableType": "Continuous",
                },
            },
        },
    ],
)
def test_format_and_transformation_schema_validation(
    data_dict, neurobagel_test_config
):
    """
    A data dictionary where continuous columns have either a valid 'Format' or 'Transformation' field
    should pass validation without errors.
    """
    pheno_utils.validate_data_dict(data_dict, neurobagel_test_config)


@pytest.mark.parametrize(
    "raw_data_dict,expected_data_dict,expected_warnings",
    [
        (
            {
                "participant_id": {
                    "Description": "Participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age": {
                    "Description": "Participant age",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            {
                "participant_id": {
                    "Description": "Participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age": {
                    "Description": "Participant age",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            0,
        ),
        (
            {
                "subject_id": {
                    "Description": "Subject ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "recruitment_age": {
                    "Description": "Recruitment age",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Transformation": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            {
                "subject_id": {
                    "Description": "Subject ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "recruitment_age": {
                    "Description": "Recruitment age",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromEuro",
                            "Label": "european decimal value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            1,
        ),
        (
            {
                "participant_id": {
                    "Description": "Participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age_iso8601": {
                    "Description": "Participant age in ISO8601 format",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Transformation": {
                            "TermURL": "nb:FromISO8601",
                            "Label": "period of time defined according to the ISO8601 standard",
                        },
                        "VariableType": "Continuous",
                    },
                },
                "age": {
                    "Description": "Age in years",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Transformation": {
                            "TermURL": "nb:FromFloat",
                            "Label": "float value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            {
                "participant_id": {
                    "Description": "Participant ID",
                    "Annotations": {
                        "IsAbout": {
                            "TermURL": "nb:ParticipantID",
                            "Label": "Unique participant identifier",
                        },
                        "VariableType": "Identifier",
                    },
                },
                "age_iso8601": {
                    "Description": "Participant age in ISO8601 format",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromISO8601",
                            "Label": "period of time defined according to the ISO8601 standard",
                        },
                        "VariableType": "Continuous",
                    },
                },
                "age": {
                    "Description": "Age in years",
                    "Annotations": {
                        "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                        "Format": {
                            "TermURL": "nb:FromFloat",
                            "Label": "float value",
                        },
                        "VariableType": "Continuous",
                    },
                },
            },
            1,
        ),
    ],
)
def test_convert_transformation_to_format(
    raw_data_dict,
    expected_data_dict,
    expected_warnings,
    caplog,
    propagate_warnings,
):
    """If any 'Transformation' keys are found in a data dictionary, they should be converted to 'Format' for downstream operations."""

    converted_data_dict = pheno_utils.convert_transformation_to_format(
        raw_data_dict
    )

    assert converted_data_dict == expected_data_dict
    assert len(caplog.records) == expected_warnings
    # Only check the warning message if there are any warnings
    for warning in caplog.records:
        assert "contains a deprecated 'Transformation' key" in warning.message


def test_additional_config_help_text(monkeypatch):
    """Test that the additional help text for the config option is generated correctly when no configurations are available."""
    monkeypatch.setattr(mappings, "CONFIG_NAMESPACES_MAPPING", [])
    assert (
        "Failed to locate any community configurations."
        in pheno_utils.additional_config_help_text()
    )


def test_get_available_configs(mock_config_namespaces_mapping):
    """Test the function returns a correct list of config names from a configuration namespaces mapping file."""
    assert pheno_utils.get_available_configs(
        mock_config_namespaces_mapping
    ) == [
        "Neurobagel",
        "Ontario Brain Institute",
    ]


def test_get_supported_namespaces_for_config(
    mock_config_namespaces_mapping, monkeypatch
):
    """Test the function correctly returns the supported namespaces for a given config name."""
    monkeypatch.setattr(
        mappings, "CONFIG_NAMESPACES_MAPPING", mock_config_namespaces_mapping
    )
    assert pheno_utils.get_supported_namespaces_for_config("Neurobagel") == {
        "nb": "http://neurobagel.org/vocab/",
        "ncit": "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl#",
        "snomed": "http://purl.bioontology.org/ontology/SNOMEDCT/",
    }


@pytest.mark.parametrize(
    "data_dict",
    [
        {
            "participant_id": {
                "Description": "Participant ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:ParticipantID",
                        "Label": "Subject Unique Identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
            "session_id": {
                "Description": "Session ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:SessionID",
                        "Label": "Unique session identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
        },
        {
            "participant_id": {
                "Description": "A participant ID",
                "Annotations": {
                    "IsAbout": {
                        "TermURL": "nb:ParticipantID",
                        "Label": "Subject Unique Identifier",
                    },
                    "VariableType": "Identifier",
                },
            },
            "age": {
                "Description": "Participant age",
            },
        },
    ],
)
def test_only_id_columns_annotated_raises_error(
    data_dict, propagate_warnings, caplog, neurobagel_test_config
):
    pheno_utils.validate_data_dict(data_dict, neurobagel_test_config)
    assert len(caplog.records) == 1
    assert (
        "only columns annotated in the data dictionary are participant ID or session ID"
        in caplog.text
    )


def test_get_transformed_row_for_table():
    """
    Test that specified columns of a row of raw values are correctly transformed according to annotations,
    including preserving IDs, handling missing values appropriately, and determining assessment availability.
    """
    raw_row = pd.Series(
        {
            "participant_id": "sub-01",
            "session_id": "ses-01",
            "sex": "M",
            "diagnosis": "NA",
            "age": "P50Y3M",
            "tool1_item1": "20",
            "tool1_item2": "NA",
        }
    )
    expected_transformed_row = pd.Series(
        {
            "nb:ParticipantID": "sub-01",
            "nb:SessionID": "ses-01",
            "nb:Sex": "snomed:248153007",
            "nb:Diagnosis": "",
            "nb:Age": 50.25,
            "snomed:859351000000102": "nb:available",
        }
    )
    data_dict = {
        "participant_id": {
            "Description": "A participant ID",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:ParticipantID",
                    "Label": "Subject Unique Identifier",
                },
                "VariableType": "Identifier",
            },
        },
        "session_id": {
            "Description": "A session ID",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:SessionID",
                    "Label": "Unique session identifier",
                },
                "VariableType": "Identifier",
            },
        },
        "age": {
            "Description": "Age of the participant",
            "Annotations": {
                "IsAbout": {"TermURL": "nb:Age", "Label": "Age"},
                "Format": {
                    "TermURL": "nb:FromISO8601",
                    "Label": "ISO8601 period of time",
                },
                "VariableType": "Continuous",
            },
        },
        "sex": {
            "Description": "Sex",
            "Levels": {"M": "Male", "F": "Female"},
            "Annotations": {
                "IsAbout": {"TermURL": "nb:Sex", "Label": "Sex"},
                "Levels": {
                    "M": {"TermURL": "snomed:248153007", "Label": "Male"},
                    "F": {"TermURL": "snomed:248152002", "Label": "Female"},
                },
                "MissingValues": ["NA"],
                "VariableType": "Categorical",
            },
        },
        "diagnosis": {
            "Description": "Primary diagnosis",
            "Levels": {"PAT": "Patient", "CTRL": "Healthy control"},
            "Annotations": {
                "IsAbout": {"TermURL": "nb:Diagnosis", "Label": "Diagnosis"},
                "Levels": {
                    "PAT": {
                        "TermURL": "snomed:406506008",
                        "Label": "Attention deficit hyperactivity disorder",
                    },
                    "CTRL": {
                        "TermURL": "ncit:C94342",
                        "Label": "Healthy control",
                    },
                },
                "MissingValues": ["NA"],
                "VariableType": "Categorical",
            },
        },
        "tool1_item1": {
            "Description": "item 1 scores for tool1",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:Assessment",
                    "Label": "Assessment tool",
                },
                "IsPartOf": {
                    "TermURL": "snomed:859351000000102",
                    "Label": "Montreal cognitive assessment",
                },
                "MissingValues": ["NA"],
                "VariableType": "Collection",
            },
        },
        "tool1_item2": {
            "Description": "item 2 scores for tool1",
            "Annotations": {
                "IsAbout": {
                    "TermURL": "nb:Assessment",
                    "Label": "Assessment tool",
                },
                "IsPartOf": {
                    "TermURL": "snomed:859351000000102",
                    "Label": "Montreal cognitive assessment",
                },
                "MissingValues": ["NA"],
                "VariableType": "Collection",
            },
        },
    }
    collection_mapping = {
        "snomed:859351000000102": ["tool1_item1", "tool1_item2"]
    }

    transformed_row = pd.Series(
        pheno_utils.get_transformed_row_for_table(
            columns=[
                "participant_id",
                "session_id",
                "sex",
                "diagnosis",
                "age",
                "tool1_item1",
                "tool1_item2",
            ],
            row=raw_row,
            data_dict=data_dict,
            collection_mapping=collection_mapping,
        )
    )

    assert_series_equal(
        transformed_row,
        expected_transformed_row,
        check_like=True,
        check_exact=False,
        atol=0.01,
    )


@pytest.mark.parametrize(
    "incomplete_dataset_desc,expected_incomplete_fields",
    [
        (
            {
                "Name": "Test Dataset",
                "Authors": ["First Author", "Second Author"],
                "ReferencesAndLinks": [
                    "https://mydataset.org",
                    "https://doi.org/10.1234/example-doi",
                ],
                "Keywords": ["Parkinson's Disease", "fMRI"],
            },
            {
                "RepositoryURL",
                "AccessInstructions",
                "AccessType",
                "AccessEmail",
                "AccessLink",
            },
        ),
        (
            {
                "Name": "Test Dataset",
                "Authors": ["First Author", "Second Author"],
                "ReferencesAndLinks": [
                    "https://mydataset.org",
                    "https://doi.org/10.1234/example-doi",
                ],
                "Keywords": ["Parkinson's Disease", "fMRI"],
            },
            {
                "RepositoryURL",
                "AccessInstructions",
                "AccessType",
                "AccessEmail",
                "AccessLink",
            },
        ),
        (
            {
                "Name": "Test Dataset",
                "Authors": [],
                "ReferencesAndLinks": [],
                "Keywords": [],
                "RepositoryURL": "https://datasets.datalad.org/mydataset",
                "AccessInstructions": "Submit a data access request at https://mydataset.org/access",
                "AccessType": "restricted",
                "AccessEmail": "first.author@gmail.com",
                "AccessLink": "https://datasets.datalad.org/access",
            },
            {"Authors", "ReferencesAndLinks", "Keywords"},
        ),
    ],
)
def test_unset_optional_dataset_desc_fields_are_detected(
    incomplete_dataset_desc, expected_incomplete_fields
):
    """Test that unset optional fields in dataset_description are correctly identified as incomplete."""
    validated_dataset_desc, incomplete_optional_fields = (
        pheno_utils.get_validated_dataset_description_and_incomplete_fields(
            incomplete_dataset_desc
        )
    )
    assert incomplete_optional_fields == expected_incomplete_fields


def test_whitespace_optional_dataset_desc_fields_treated_as_unset():
    """
    Test that optional dataset description fields with whitespace-only values are:
    - detected as incomplete optional fields
    - treated as unset and replaced with their default values when creating the DatasetDescription instance
    """
    dataset_desc_with_whitespace_fields = {
        "Name": "Test Dataset",
        "Authors": [""],
        "ReferencesAndLinks": ["    "],
        "Keywords": ["\n\n"],
        "RepositoryURL": "",
        "AccessInstructions": "",
        "AccessType": "restricted",
        "AccessEmail": "    ",
        "AccessLink": " ",
    }
    expected_incomplete_fields = {
        "Authors",
        "ReferencesAndLinks",
        "Keywords",
        "RepositoryURL",
        "AccessInstructions",
        "AccessEmail",
        "AccessLink",
    }
    expected_validated_fields = {
        "Name": "Test Dataset",
        "Authors": [],
        "ReferencesAndLinks": [],
        "Keywords": [],
        "RepositoryURL": None,
        "AccessInstructions": None,
        "AccessType": "restricted",
        "AccessEmail": None,
        "AccessLink": None,
    }

    validated_dataset_desc, incomplete_optional_fields = (
        pheno_utils.get_validated_dataset_description_and_incomplete_fields(
            dataset_desc_with_whitespace_fields
        )
    )
    assert incomplete_optional_fields == expected_incomplete_fields
    assert (
        validated_dataset_desc.model_dump(by_alias=True, mode="json")
        == expected_validated_fields
    )


def test_valid_complete_dataset_description_passes_validation(
    caplog, propagate_warnings
):
    """
    Test that a complete, valid dataset description does not raise validation errors or warnings.
    """
    valid_dataset_desc = {
        "Name": "Test Dataset",
        "Authors": ["First Author", "Second Author"],
        "ReferencesAndLinks": [
            "https://mydataset.org",
            "https://doi.org/10.1234/example-doi",
            "Doe J. (2026). Study name. Journal Name, 2, 234001.",
        ],
        "Keywords": ["Parkinson's Disease", "fMRI"],
        "RepositoryURL": "https://datasets.datalad.org/mydataset",
        "AccessInstructions": "Submit a data access request at https://mydataset.org/access",
        "AccessType": "restricted",
        "AccessEmail": "first.author@gmail.com",
        "AccessLink": "https://mydataset.org/access",
    }
    pheno_utils.parse_dataset_description(valid_dataset_desc)
    assert len(caplog.records) == 0


@pytest.mark.parametrize(
    "incomplete_dataset_desc",
    [
        {"Name": "Test Dataset"},
        {
            "Name": "Test Dataset",
            "Authors": [],
            "ReferencesAndLinks": [],
            "Keywords": [],
            "RepositoryURL": "",
            "AccessInstructions": "",
            "AccessEmail": "",
            "AccessLink": "",
        },
        {
            "Name": "Test Dataset",
            "BIDSVersion": "1.6.0",  # from BIDS dataset_description.json
            "DatasetType": "raw",  # from BIDS dataset_description.json
        },
    ],
)
def test_incomplete_dataset_description_raises_warning(
    incomplete_dataset_desc, caplog, propagate_warnings
):
    """Test that incomplete optional fields in a dataset description raise an informative warning without erroring out."""
    pheno_utils.parse_dataset_description(incomplete_dataset_desc)

    assert len(caplog.records) == 1
    assert caplog.records[0].levelname == "WARNING"
    assert (
        "is missing or has empty values for the following recommended fields"
        in caplog.records[0].message
    )


@pytest.mark.parametrize(
    "invalid_dataset_desc, invalid_fields",
    [
        ({"Name": ""}, ["Name"]),
        ({"Name": None}, ["Name"]),
        (
            {
                "Name": "Test Dataset",
                "Authors": None,  # must be omitted or a list
                "AccessType": "unknown",  # unrecognized access type
                "AccessEmail": "invalid email",  # not a valid email
                "AccessLink": 12345,  # not a valid URL
            },
            ["Authors", "AccessType", "AccessEmail", "AccessLink"],
        ),
    ],
)
def test_invalid_dataset_description_raises_error(
    invalid_dataset_desc, invalid_fields
):
    """Test that an invalid dataset description raises a validation error."""
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.parse_dataset_description(invalid_dataset_desc)

    error_message = str(exc_info.value)
    assert "does not match the expected schema" in error_message
    for invalid_field in invalid_fields:
        assert invalid_field in error_message


@pytest.mark.parametrize("field", ["RepositoryURL", "AccessLink"])
@pytest.mark.parametrize(
    "url", ["www.example.org", "  WWW.EXAMPLE.ORG/data  "]
)
def test_dataset_description_explains_missing_url_scheme(field, url):
    """Explain how to fix scheme-less web URLs in dataset descriptions."""
    with pytest.raises(BagelValidationError) as exc_info:
        pheno_utils.parse_dataset_description(
            {"Name": "Test Dataset", field: url}
        )

    message = str(exc_info.value)
    assert field in message
    assert "Include an http:// or https:// scheme in the URL." in message
