import pytest
from packaging.version import Version

from bagel import mappings
from bagel.cli import bagel


@pytest.mark.parametrize(
    "command",
    ["bids2tsv", "create"],
)
@pytest.mark.parametrize(
    "help_flag",
    ["--help", "-h"],
)
def test_help_option_override_printed_in_command_help(
    runner, command, help_flag, caplog, disable_rich_markup
):
    """Test that a help option is still displayed in the help text for commands that override the default help option."""
    result = runner.invoke(bagel, [command, help_flag])
    assert result.exit_code == 0
    assert len(caplog.records) == 0
    assert "Show this message and exit" in result.output


def test_create_help_lists_config_choices(runner, disable_rich_markup):
    """The config option should list every available community by name."""
    result = runner.invoke(bagel, ["create", "--help"], terminal_width=240)

    assert result.exit_code == 0
    choices = "|".join(
        config["config_name"] for config in mappings.CONFIG_NAMESPACES_MAPPING
    )
    assert choices
    assert choices.casefold() in result.output.casefold()


def test_create_rejects_unknown_config(runner, disable_rich_markup):
    """An unknown configuration should produce a CLI usage error."""
    result = runner.invoke(
        bagel,
        ["create", "--config", "unknown-community"],
        catch_exceptions=False,
    )

    assert result.exit_code == 2
    assert "unknown-community" in result.output
    assert mappings.DEFAULT_CONFIG.casefold() in result.output.casefold()


@pytest.mark.parametrize(
    "command",
    ["bids2tsv", "create"],
)
def test_help_printed_if_no_args(runner, command, caplog, disable_rich_markup):
    """Test that the command help is printed if no arguments are provided."""
    result = runner.invoke(bagel, [command])
    assert len(caplog.records) == 0
    assert f"{command} [OPTIONS]" in result.output


def test_version_option(runner, caplog):
    """Test that bagel --version prints a valid package version number."""
    result = runner.invoke(bagel, ["--version"])
    output = result.output.strip()
    # output has the format 'bagel X.Y.Z'
    # this will error out if the version is empty or not a valid version string
    version = Version(output.split(" ", 1)[1])

    assert result.exit_code == 0
    assert len(caplog.records) == 0
    assert output.startswith("bagel")
    assert version != Version("0.0.0")
