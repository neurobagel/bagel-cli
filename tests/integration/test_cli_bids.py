import pandas as pd
import pytest

from bagel import models
from bagel.cli import _StopProcessing, bagel, process_bids
from bagel.logger import VerbosityLevel
from bagel.utilities import bids_utils, file_utils
from tests import utils


@pytest.mark.parametrize(
    "bids_labels,pheno_label,matched",
    [
        (["sub-1234"], "1234", True),
        (["sub-1234"], "sub-1234", True),
        (["1234"], "1234", True),
        (["sub-12345"], "1234", False),
        (["sub-Abc"], "abc", False),
        (["sub-1234", "1234"], "1234", False),
    ],
)
def test_bids_subject_prefix_matching(
    tmp_path, monkeypatch, bids_labels, pheno_label, matched
):
    monkeypatch.setattr(
        bids_utils,
        "fetch_bids_terms_vocab",
        lambda: [
            {"namespace_prefix": "nb", "terms": [{"abbreviation": "T1w", "id": "T1w"}]}
        ],
    )
    subject = models.Subject(hasLabel=pheno_label, hasSession=[])
    graph_dataset = models.Dataset(hasLabel="Example", hasSamples=[subject])
    bids_table = pd.DataFrame(
        {
            "sub": bids_labels,
            "ses": [""] * len(bids_labels),
            "suffix": ["T1w"] * len(bids_labels),
            "path": [f"{label}/anat/example.nii.gz" for label in bids_labels],
        }
    )

    if not matched:
        with pytest.raises(_StopProcessing):
            process_bids(bids_table, tmp_path, graph_dataset, VerbosityLevel.ERROR)
        assert subject.hasSession == []
        return

    process_bids(bids_table, tmp_path, graph_dataset, VerbosityLevel.ERROR)
    assert subject.hasLabel == pheno_label
    assert len(subject.hasSession) == 1
    assert subject.hasSession[0].hasFilePath == (tmp_path / bids_labels[0]).as_posix()


@pytest.fixture(scope="function")
def synthetic_dataset_bids_tsv(test_data):
    """Return the path to the BIDS TSV file for the bids-examples synthetic dataset."""
    return test_data / "bids_metadata_synthetic.tsv"


@pytest.fixture(scope="function")
def synthetic_dataset_phenotypic_inputs(
    test_data_upload_path, example_dataset_description
):
    """Return option values for the example phenotypic input files corresponding to the synthetic dataset."""
    return [
        "--pheno",
        test_data_upload_path / "example_synthetic.tsv",
        "--dictionary",
        test_data_upload_path / "example_synthetic.json",
        "--dataset-description",
        example_dataset_description,
    ]


def test_bids_valid_inputs_run_successfully(
    runner,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    load_test_json,
):
    """
    Basic smoke test for the "create" command using only phenotypic and BIDS inputs.

    Also performs a sanity check that an @context is present in the output JSONLD.
    """
    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--output",
            temp_output_jsonld_path,
        ],
    )
    assert result.exit_code == 0, f"Errored out. STDOUT: {result.output}"
    assert (
        temp_output_jsonld_path
    ).exists(), "The pheno_bids.jsonld output was not created."

    output = load_test_json(temp_output_jsonld_path)
    assert (
        output.get("@context") is not None
    ), "The output JSONLD is missing an @context."


def test_imaging_sessions_have_expected_labels(
    runner,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    load_test_json,
):
    """Check that the imaging sessions in the JSONLD output have the expected session labels."""
    runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--output",
            temp_output_jsonld_path,
        ],
    )

    output = load_test_json(temp_output_jsonld_path)

    for sub in output["hasSamples"]:
        # all subjects in the BIDS synthetic dataset are expected to have 4 sessions total
        assert 4 == len(sub["hasSession"])

        imaging_ses_labels = [
            ses["hasLabel"]
            for ses in sub["hasSession"]
            if ses["schemaKey"] == "ImagingSession"
        ]

        assert sorted(imaging_ses_labels) == ["ses-01", "ses-02"]


def test_imaging_sessions_created_for_bids_metadata(
    runner,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    load_test_json,
):
    """
    Check that the JSONLD output contains the expected total number of imaging sessions with
    acquisition metadata.
    """

    runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--output",
            temp_output_jsonld_path,
        ],
    )

    output = load_test_json(temp_output_jsonld_path)

    sessions_with_acq_metadata = []
    for sub in output["hasSamples"]:
        for ses in sub["hasSession"]:
            if (
                ses["schemaKey"] == "ImagingSession"
                and ses.get("hasAcquisition") is not None
            ):
                sessions_with_acq_metadata.append(ses)

    assert len(sessions_with_acq_metadata) == 10


def test_bids_metadata_added_to_existing_imaging_sessions(
    runner,
    test_data_upload_path,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    load_test_json,
):
    """
    Check that the JSONLD output contains the expected total number of imaging sessions with
    acquisition and completed pipeline metadata when both BIDS and processing pipeline metadata
    are provided as input.
    """

    runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--processing-status",
            test_data_upload_path / "nipoppy_proc_status_synthetic.tsv",
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--output",
            temp_output_jsonld_path,
        ],
    )

    output = load_test_json(temp_output_jsonld_path)

    sessions_with_acq_metadata = []
    sessions_with_acq_and_pipe_metadata = []
    for sub in output["hasSamples"]:
        for ses in sub["hasSession"]:
            if (
                ses["schemaKey"] == "ImagingSession"
                and ses.get("hasAcquisition") is not None
            ):
                sessions_with_acq_metadata.append(ses)
                if ses.get("hasCompletedPipeline") is not None:
                    sessions_with_acq_and_pipe_metadata.append(ses)

    assert len(sessions_with_acq_metadata) == 10
    assert len(sessions_with_acq_and_pipe_metadata) == 3


def test_imaging_sessions_have_correct_paths(
    runner,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    load_test_json,
):
    """
    Check that an imaging session path in the JSONLD is correctly constructed from the
    subject and session IDs from the BIDS table and the dataset root directory when provided.
    """
    runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--imaging-source-dir",
            "/public_datasets/dataset01",
            "--output",
            temp_output_jsonld_path,
        ],
    )

    pheno_bids = load_test_json(temp_output_jsonld_path)
    subject = next(
        sub for sub in pheno_bids["hasSamples"] if sub["hasLabel"] == "sub-01"
    )
    session = next(
        ses
        for ses in subject["hasSession"]
        if ses["hasLabel"] == "ses-01" and ses["schemaKey"] == "ImagingSession"
    )
    assert session["hasFilePath"] == "/public_datasets/dataset01/sub-01/ses-01"


def test_relative_source_dir_path_raises_error(
    runner,
    synthetic_dataset_phenotypic_inputs,
    temp_output_jsonld_path,
    disable_rich_markup,
):
    """Check that a relative source directory path raises an error."""
    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--imaging-source-dir",
            "data/bids",
            "--output",
            temp_output_jsonld_path,
        ],
        catch_exceptions=False,
    )
    assert result.exit_code != 0
    assert "must be an absolute path" in result.output


def test_some_unsupported_suffixes_in_bids_table_raises_warning(
    runner,
    tmp_path,
    synthetic_dataset_phenotypic_inputs,
    temp_output_jsonld_path,
    load_test_json,
    disable_rich_markup,
    propagate_info,
    caplog,
):
    """
    Check that when the input BIDS table contains some unsupported suffixes:
    - an informative warning is logged
    - info is logged about the suffixes that WILL be added to the graph data
    - the unsupported suffixes are dropped in the graph data output
    """
    row_data = [
        [
            "sub-01",
            "ses-01",
            "unsupported1",  # unsupported_suffix
            "/data/synthetic/sub-01/anat/sub-01_ses-01_unsupported1.nii.gz",
        ],
        [
            "sub-01",
            "ses-01",
            "bold",
            "/data/synthetic/sub-01/func/sub-01_ses-01_task-rest_bold.nii.gz",
        ],
        [
            "sub-02",
            "ses-01",
            "unsupported1",  # unsupported_suffix
            "/data/synthetic/sub-02/anat/sub-02_ses-01_unsupported1.nii.gz",
        ],
        [
            "sub-02",
            "ses-01",
            "bold",
            "/data/synthetic/sub-02/func/sub-02_ses-01_task-rest_bold.nii.gz",
        ],
    ]
    bids_table = pd.DataFrame(
        row_data, columns=["sub", "ses", "suffix", "path"]
    )
    bids_table.to_csv(tmp_path / "bids.tsv", sep="\t", index=False)

    runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            tmp_path / "bids.tsv",
            "--output",
            temp_output_jsonld_path,
        ],
        catch_exceptions=False,
    )

    output = load_test_json(temp_output_jsonld_path)
    contrasts = utils.get_values_by_key(output, "hasContrastType")
    warnings = [
        record.msg
        for record in caplog.records
        if record.levelname == "WARNING"
    ]

    assert len(warnings) == 1
    for warning_substr in [
        "suffixes unsupported by Neurobagel",
        "unsupported1",
    ]:
        assert warning_substr in warnings[0]
    for info_substr in [
        "the following Neurobagel-supported imaging modalities will be added",
        "bold",
    ]:
        assert info_substr in caplog.text
    assert all(
        contrast["identifier"] == "nidm:FlowWeighted" for contrast in contrasts
    )


@pytest.mark.parametrize(
    "strict_flag,expected_exit_code,num_expected_errors,is_output_expected",
    [
        (["--strict"], 1, 2, False),
        ([], 0, 1, True),
    ],
)
def test_all_unsupported_suffixes_in_bids_table_raises_error(
    runner,
    tmp_path,
    synthetic_dataset_phenotypic_inputs,
    temp_output_jsonld_path,
    disable_rich_markup,
    propagate_errors,
    caplog,
    strict_flag,
    expected_exit_code,
    num_expected_errors,
    is_output_expected,
):
    """
    Check that a BIDS table containing only unsupported suffixes raises an error,
    and the command exits gracefully when strict mode is enabled.
    """
    row_data = [
        [
            "sub-01",
            "ses-01",
            "unsupported1",
            "/data/synthetic/sub-01/anat/sub-01_ses-01_unsupported1.nii.gz",
        ],
        [
            "sub-01",
            "ses-01",
            "unsupported2",
            "/data/synthetic/sub-01/func/sub-01_ses-01_unsupported2.nii.gz",
        ],
        [
            "sub-02",
            "ses-01",
            "unsupported1",
            "/data/synthetic/sub-02/anat/sub-02_ses-01_unsupported1.nii.gz",
        ],
        [
            "sub-02",
            "ses-01",
            "unsupported2",
            "/data/synthetic/sub-02/func/sub-02_ses-01_unsupported2.nii.gz",
        ],
    ]
    bids_table = pd.DataFrame(
        row_data, columns=["sub", "ses", "suffix", "path"]
    )
    bids_table.to_csv(tmp_path / "bids.tsv", sep="\t", index=False)

    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            tmp_path / "bids.tsv",
            "--output",
            temp_output_jsonld_path,
            *strict_flag,
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == expected_exit_code
    assert temp_output_jsonld_path.exists() == is_output_expected
    assert len(caplog.records) == num_expected_errors
    assert "No Neurobagel-supported BIDS suffixes found" in caplog.text


@pytest.mark.parametrize(
    "strict_flag,expected_exit_code,num_expected_errors,is_output_expected",
    [
        (["--strict"], 1, 2, False),
        ([], 0, 1, True),
    ],
)
def test_bids_table_missing_required_columns_raises_error(
    runner,
    tmp_path,
    synthetic_dataset_phenotypic_inputs,
    temp_output_jsonld_path,
    disable_rich_markup,
    propagate_errors,
    caplog,
    strict_flag,
    expected_exit_code,
    num_expected_errors,
    is_output_expected,
):
    """
    Test that the command raises an error when provided a BIDS table missing a required column,
    and exits gracefully when strict mode is enabled.
    """
    bids_table = pd.DataFrame(
        [
            [
                "sub-01",
                "ses-01",
                "/data/synthetic/sub-01/anat/sub-01_ses-01_T1w.nii",
            ],
            [
                "sub-01",
                "ses-01",
                "/data/synthetic/sub-01/func/sub-01_ses-01_task-rest_bold.nii",
            ],
            [
                "sub-02",
                "ses-01",
                "/data/synthetic/sub-02/ses-01/anat/sub-02_ses-01_T1w.nii",
            ],
            [
                "sub-02",
                "ses-01",
                "/data/synthetic/sub-02/ses-01/func/sub-02_ses-01_task-rest_bold.nii",
            ],
        ],
        columns=["sub", "ses", "path"],  # missing 'suffix' column
    )
    bids_table.to_csv(tmp_path / "bids.tsv", sep="\t", index=False)

    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            tmp_path / "bids.tsv",
            "--output",
            temp_output_jsonld_path,
            *strict_flag,
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == expected_exit_code
    assert temp_output_jsonld_path.exists() == is_output_expected
    assert len(caplog.records) == num_expected_errors
    assert "BIDS table does not match the expected schema" in caplog.text
    assert "suffix" in caplog.text


def test_no_error_when_bids_table_id_columns_have_no_prefixes(
    runner,
    tmp_path,
    test_data,
    test_data_upload_path,
    temp_output_jsonld_path,
    load_test_json,
):
    """
    Test that when BIDS table 'sub' and 'ses' columns do not include "sub-" and "ses-" prefixes, respectively,
    the command runs successfully and IDs in the output JSONLD also do not include these prefixes.
    """
    bids_table = pd.DataFrame(
        [
            [
                "01",
                "01",
                "T1w",
                "/data/synthetic/sub-01/ses-01/anat/sub-01_ses-01_T1w.nii.gz",
            ],
            [
                "01",
                "01",
                "bold",
                "/data/synthetic/sub-01/ses-01/func/sub-01_ses-01_task-nback_run-01_bold.nii.gz",
            ],
            [
                "02",
                "01",
                "T1w",
                "/data/synthetic/sub-02/ses-01/anat/sub-02_ses-01_T1w.nii.gz",
            ],
            [
                "02",
                "01",
                "bold",
                "/data/synthetic/sub-02/ses-01/func/sub-02_ses-01_task-nback_run-01_bold.nii.gz",
            ],
        ],
        columns=["sub", "ses", "suffix", "path"],
    )
    bids_table.to_csv(tmp_path / "bids.tsv", sep="\t", index=False)

    result = runner.invoke(
        bagel,
        [
            "create",
            "--pheno",
            test_data / "example_synthetic_no_id_prefixes.tsv",
            "--dictionary",
            test_data_upload_path / "example_synthetic.json",
            "--dataset-description",
            test_data_upload_path / "synthetic_dataset_description.json",
            "--bids-table",
            tmp_path / "bids.tsv",
            "--output",
            temp_output_jsonld_path,
        ],
        catch_exceptions=False,
    )

    output = load_test_json(temp_output_jsonld_path)

    output_sub_ids = set()
    output_ses_ids = set()
    for sub in output["hasSamples"]:
        output_sub_ids.add(sub["hasLabel"])
        for ses in sub["hasSession"]:
            output_ses_ids.add(ses["hasLabel"])
    sub01 = next(
        sub for sub in output["hasSamples"] if sub["hasLabel"] == "01"
    )
    sub01_imaging_ses01 = next(
        ses
        for ses in sub01["hasSession"]
        if ses["hasLabel"] == "01" and ses["schemaKey"] == "ImagingSession"
    )

    assert result.exit_code == 0
    assert temp_output_jsonld_path.exists()
    assert all(not item.startswith("sub-") for item in output_sub_ids)
    assert all(not item.startswith("ses-") for item in output_ses_ids)
    assert sub01_imaging_ses01["hasFilePath"] == "01/01"


def test_warning_when_bids_source_dir_provided_without_bids_table(
    runner,
    synthetic_dataset_phenotypic_inputs,
    temp_output_jsonld_path,
    caplog,
    propagate_warnings,
):
    """
    Test that when a BIDS source directory is provided to 'bagel create' without corresponding a BIDS table input,
    the create command raises a warning but continues processing.
    """
    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--imaging-source-dir",
            "/data/neurobagel/synthetic",
            "--output",
            temp_output_jsonld_path,
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert temp_output_jsonld_path.exists()
    assert len(caplog.records) == 1
    assert (
        "imaging source directory path was provided without a corresponding valid BIDS metadata table"
        in caplog.text
    )


@pytest.mark.parametrize(
    "strict_flag,expected_exit_code,num_expected_errors,is_output_expected",
    [
        (["--strict"], 1, 2, False),
        ([], 0, 1, True),
    ],
)
def test_app_raises_error_given_bids_inputs_and_failed_imaging_vocab_fetching(
    runner,
    synthetic_dataset_phenotypic_inputs,
    synthetic_dataset_bids_tsv,
    temp_output_jsonld_path,
    caplog,
    propagate_errors,
    monkeypatch,
    strict_flag,
    expected_exit_code,
    num_expected_errors,
    is_output_expected,
):
    """
    Test that if the imaging vocabulary fetching fails when a BIDS table is provided,
    the app logs an informative error and exits gracefully when strict mode is enabled.
    """
    monkeypatch.setattr(
        file_utils,
        "request_file",
        lambda url, backup_path: ([], "Network unreachable"),
    )

    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            synthetic_dataset_bids_tsv,
            "--output",
            temp_output_jsonld_path,
            *strict_flag,
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == expected_exit_code
    assert temp_output_jsonld_path.exists() == is_output_expected
    assert len(caplog.records) == num_expected_errors
    assert "Failed to load the imaging modality vocabulary" in caplog.text


@pytest.mark.parametrize(
    "strict_flag,expected_exit_code,num_expected_errors,is_output_expected",
    [
        (["--strict"], 1, 2, False),
        ([], 0, 1, True),
    ],
)
def test_app_raises_error_for_bids_and_pheno_subject_id_mismatch(
    runner,
    synthetic_dataset_phenotypic_inputs,
    tmp_path,
    temp_output_jsonld_path,
    caplog,
    propagate_errors,
    strict_flag,
    expected_exit_code,
    num_expected_errors,
    is_output_expected,
):
    """
    Test that if the subject IDs in the BIDS table do not match those in the phenotypic data,
    the app logs an informative error and exits gracefully when strict mode is enabled.
    """
    expected_error_message = [
        "2 subject IDs not found in the phenotypic table",
        "sub-990",
        "sub-991",
    ]

    bids_table = pd.DataFrame(
        [
            [
                "sub-990",
                "ses-01",
                "T1w",
                "/data/synthetic/sub-01/ses-01/anat/sub-990_ses-01_T1w.nii.gz",
            ],
            [
                "sub-990",
                "ses-01",
                "bold",
                "/data/synthetic/sub-01/ses-01/func/sub-990_ses-01_task-nback_run-01_bold.nii.gz",
            ],
            [
                "sub-991",
                "ses-01",
                "T1w",
                "/data/synthetic/sub-02/ses-01/anat/sub-991_ses-01_T1w.nii.gz",
            ],
            [
                "sub-991",
                "ses-01",
                "bold",
                "/data/synthetic/sub-02/ses-01/func/sub-991_ses-01_task-nback_run-01_bold.nii.gz",
            ],
        ],
        columns=["sub", "ses", "suffix", "path"],
    )
    bids_table.to_csv(tmp_path / "bids.tsv", sep="\t", index=False)

    result = runner.invoke(
        bagel,
        [
            "create",
            *synthetic_dataset_phenotypic_inputs,
            "--bids-table",
            tmp_path / "bids.tsv",
            "--output",
            temp_output_jsonld_path,
            *strict_flag,
        ],
        catch_exceptions=False,
    )

    assert result.exit_code == expected_exit_code
    assert temp_output_jsonld_path.exists() == is_output_expected
    assert len(caplog.records) == num_expected_errors
    assert all(
        expected_substr in caplog.text
        for expected_substr in expected_error_message
    )
