"""Repeated analysis runs should release charts and assemble one final grid."""
import json
from pathlib import Path
from types import SimpleNamespace

from matplotlib import pyplot as plt
from matplotlib.figure import Figure
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from analysis_scripts import pdf_generator as charts


def test_repeated_analysis_saves_one_grid_and_releases_figures(tmp_path, monkeypatch):
    monkeypatch.setattr(charts, 'PDF_FOLDER', str(tmp_path))
    # Keep the orchestration test fast while exercising every fitting branch.
    names = ('gamma', 'expon', 'chi2', 'cauchy', 'invgauss', 'laplace', 'levy',
             'logistic', 'lognorm', 'maxwell', 'norm', 'rayleigh', 'weibull_min')
    monkeypatch.setattr(charts, 'ss', SimpleNamespace(**{name: norm for name in names}))
    saves = []
    savefig = Figure.savefig

    def save(fig, path, **kwargs):
        saves.append(Path(path).name)
        savefig(fig, path, **{**kwargs, 'dpi': 25})

    monkeypatch.setattr(Figure, 'savefig', save)
    monkeypatch.setattr(charts, '_preview_figure', lambda fig: pytest.fail('Analysis opened a plot window'))
    figures = []
    new_figure = charts._new_figure

    def make_figure(**kwargs):
        fig = new_figure(**kwargs)
        figures.append(fig)
        return fig

    monkeypatch.setattr(charts, '_new_figure', make_figure)
    data = np.linspace(1, 10, 30)
    impurity = pd.DataFrame({name: data for name in charts.COL_NAMES[:3]})
    spacing = pd.DataFrame({'Distance': data})
    initial_figures = plt.get_fignums()
    outputs = []
    for run in range(2):
        charts.fit_and_plot(impurity, spacing, f'run_{run}')
        assert saves.count('Combined_PDF_2x2.png') == run + 1
        assert plt.get_fignums() == initial_figures
        assert all(not fig.axes for fig in figures)
        outputs.append(json.loads((tmp_path / f'run_{run}.json').read_text()))
    assert outputs[0] == outputs[1]


def test_curve_figure_is_closed_when_save_fails(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError('Cannot save chart')

    monkeypatch.setattr(Figure, 'savefig', fail)
    initial_figures = plt.get_fignums()
    with pytest.raises(OSError, match='Cannot save chart'):
        charts.plot_best_pdf_curves(
            np.linspace(1, 10, 30), pd.DataFrame({'dist': ['normal'], 'prob': [100]}),
            save_path=str(tmp_path / 'chart.png'), show=False, n_samples=2)
    assert plt.get_fignums() == initial_figures
