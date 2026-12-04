"""Persistent diagnostics for packaged analysis, where no console is visible."""
from datetime import datetime
import traceback
from pathlib import Path
from utility.app_paths import app_data_path


def record_analysis_issue(message, error=None):
    path = Path(app_data_path('logs', 'analysis.log'))
    details = '' if error is None else ''.join(
        traceback.format_exception(type(error), error, error.__traceback__))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'[{datetime.now().isoformat(timespec="seconds")}] {message}\n{details}\n')
        return str(path)
    except OSError:
        return None
