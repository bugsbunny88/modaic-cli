"""Smoke tests: every command responds to --help."""


def test_root_help(cli_runner, app):
    result = cli_runner.invoke(app, ['--help'])
    assert result.exit_code == 0
    assert 'modaic' in result.output.lower() or 'Modaic' in result.output


def test_version(cli_runner, app):
    result = cli_runner.invoke(app, ['--version'])
    assert result.exit_code == 0
    assert '0.1.0' in result.output


def test_optimize_help(cli_runner, app):
    result = cli_runner.invoke(app, ['optimize', '--help'])
    assert result.exit_code == 0
    assert 'optimize' in result.output.lower() or 'gepa' in result.output.lower()


def test_optimize_gepa_help(cli_runner, app):
    result = cli_runner.invoke(app, ['optimize', 'gepa', '--help'])
    assert result.exit_code == 0
    assert '--config' in result.output


def test_optimize_bootstrap_help(cli_runner, app):
    result = cli_runner.invoke(app, ['optimize', 'bootstrap', '--help'])
    assert result.exit_code == 0
    assert '--trainset' in result.output


def test_optimize_vanilla_help(cli_runner, app):
    result = cli_runner.invoke(app, ['optimize', 'vanilla', '--help'])
    assert result.exit_code == 0
    assert '--trainset' in result.output


def test_program_help(cli_runner, app):
    result = cli_runner.invoke(app, ['program', '--help'])
    assert result.exit_code == 0
    assert 'program' in result.output.lower()


def test_program_load_help(cli_runner, app):
    result = cli_runner.invoke(app, ['program', 'load', '--help'])
    assert result.exit_code == 0


def test_program_save_help(cli_runner, app):
    result = cli_runner.invoke(app, ['program', 'save', '--help'])
    assert result.exit_code == 0


def test_program_inspect_help(cli_runner, app):
    result = cli_runner.invoke(app, ['program', 'inspect', '--help'])
    assert result.exit_code == 0


def test_program_push_help(cli_runner, app):
    result = cli_runner.invoke(app, ['program', 'push', '--help'])
    assert result.exit_code == 0


def test_hub_help(cli_runner, app):
    result = cli_runner.invoke(app, ['hub', '--help'])
    assert result.exit_code == 0


def test_hub_search_help(cli_runner, app):
    result = cli_runner.invoke(app, ['hub', 'search', '--help'])
    assert result.exit_code == 0


def test_hub_login_help(cli_runner, app):
    result = cli_runner.invoke(app, ['hub', 'login', '--help'])
    assert result.exit_code == 0


def test_batch_help(cli_runner, app):
    result = cli_runner.invoke(app, ['batch', '--help'])
    assert result.exit_code == 0


def test_batch_submit_help(cli_runner, app):
    result = cli_runner.invoke(app, ['batch', 'submit', '--help'])
    assert result.exit_code == 0


def test_batch_status_help(cli_runner, app):
    result = cli_runner.invoke(app, ['batch', 'status', '--help'])
    assert result.exit_code == 0


def test_batch_results_help(cli_runner, app):
    result = cli_runner.invoke(app, ['batch', 'results', '--help'])
    assert result.exit_code == 0


def test_batch_submit_no_provider_flag(cli_runner, app):
    result = cli_runner.invoke(app, ['batch', 'submit', '--help'])
    assert result.exit_code == 0
    assert '--provider' not in result.output


def test_optimize_gepa_json_error(cli_runner, app):
    result = cli_runner.invoke(
        app,
        ['optimize', '--json', 'gepa', '--config', '/nonexistent.yaml'],
    )
    assert result.exit_code != 0
    assert '"error"' in result.output or '"Config file not found' in result.output


def test_optimize_bootstrap_json_exception(cli_runner, app):
    result = cli_runner.invoke(
        app,
        ['optimize', '--json', 'bootstrap', '--trainset', '/nonexistent.jsonl'],
    )
    assert result.exit_code != 0
    assert '"error"' in result.output


def test_program_load_json_exception(cli_runner, app):
    result = cli_runner.invoke(
        app,
        ['program', '--json', 'load', '/nonexistent_path'],
    )
    assert result.exit_code != 0
    assert '"error"' in result.output
