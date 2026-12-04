from utility.app_paths import app_data_path
from utility.analysis_diagnostics import record_analysis_issue
import os
import json
import pandas as pd
import numpy as np
import scipy.stats as ss
import fitter
import matplotlib.image as mpimg
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg


def _new_figure(**kwargs):
    """Create an independent raster canvas without a Qt window or pyplot state."""
    fig = Figure(**kwargs)
    FigureCanvasAgg(fig)
    return fig


def _preview_figure(fig):
    """Optional interactive preview for direct callers on the main thread only."""
    from matplotlib import pyplot as plt
    fig.canvas.draw()
    preview, ax = plt.subplots()
    try:
        ax.imshow(np.asarray(fig.canvas.buffer_rgba()))
        ax.axis('off')
        plt.show()
    finally:
        plt.close(preview)


PDF_FOLDER = app_data_path('PDF Images')
COL_NAMES = ['Size', 'Aspect_Ratio', 'Orientation', 'Distance']

timeoutValue = 30

def pull_timeout(new_timeout):
    global timeoutValue
    timeoutValue = new_timeout

def fit_distribution_sample(data, selected_distributions): # Implement in fit_and_plot (how would this integrate with timer?)
        f = fitter.Fitter(data, distributions=selected_distributions, timeout=timeoutValue)
        f.fit(max_workers=1)
        return next(iter(f.get_best().items()))


def calculate_mle_and_fwhm(dist_name, param, x):
    dist = getattr(ss, dist_name)
    pdf = dist.pdf(x, **param)
    
    # MLE = pdf at maximum
    max_idx = np.argmax(pdf)
    x_peak = x[max_idx]
    y_peak = pdf[max_idx]

    # FWHM = width of y_peak / 2
    half_max = y_peak / 2
    indices_above_half = np.where(pdf >= half_max)[0]

    if len(indices_above_half) > 1:
        fwhm = x[indices_above_half[-1]] - x[indices_above_half[0]]
    else:
        fwhm = 0

    return x_peak, y_peak, fwhm, x[indices_above_half[0]], x[indices_above_half[-1]], half_max



def _finite_measurements(data, label, counts=None):
    values = np.asarray(data, dtype=float)
    valid = np.isfinite(values)
    if counts is not None:
        counts[label] = {'total': int(values.size), 'skipped': int(np.count_nonzero(~valid))}
    if not valid.all():
        record_analysis_issue(f'{label}: excluded {np.count_nonzero(~valid)} non-finite measurements.')
    return np.abs(values[valid])


def plot_best_pdf_curves(data, best_models_df, save_path=None, show=True, n_samples=100, x_points=1000):
    """Plot PDF curve iterations for the single most likely distribution."""

    data = _finite_measurements(data, "PDF chart")
    # --- Setup and validation ---
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)

    candidate_distributions = {
        "gamma": ss.gamma,
        "exponential": ss.expon,
        "chi-square": ss.chi2,
        "cauchy": ss.cauchy,
        "invgauss": ss.invgauss,
        "laplace": ss.laplace,
        "levy": ss.levy,
        "logistic": ss.logistic,
        "lognorm": ss.lognorm,
        "maxwell": ss.maxwell,
        "normal": ss.norm,
        "rayleigh": ss.rayleigh,
        "weibull": ss.weibull_min,
    }

    if not len(data) or best_models_df.empty or "dist" not in best_models_df.columns:
        # Overwrite the previous run's chart instead of reusing stale results.
        fig = _new_figure(figsize=(10, 6))
        try:
            ax = fig.subplots()
            ax.text(0.5, 0.5, 'No valid distribution fit available',
                    ha='center', va='center', transform=ax.transAxes)
            ax.axis('off')
            if save_path:
                fig.savefig(save_path, dpi=300, bbox_inches='tight')
        finally:
            fig.clear()
        return

    # --- Select most probable model ---
    best_model_name = best_models_df.sort_values("prob", ascending=False)["dist"].iloc[0]
    print(f"📈 Plotting PDF curve iterations for best model: {best_model_name}")

    dist = candidate_distributions.get(best_model_name)
    if dist is None:
        print(f"⚠️ Distribution '{best_model_name}' not supported.")
        return

    # --- Fit distribution and create x values ---
    xmin, xmax = np.min(data), np.max(data)
    x = np.linspace(xmin, xmax, x_points)

    try:
        params = dist.fit(data)
        if not np.isfinite(params).all():
            raise ValueError("Non-finite fitted parameters")
    except Exception as e:
        print(f"❌ Fit failed for {best_model_name}: {e}")
        return

    # --- Generate multiple perturbed parameter samples ---
    param_samples = np.array([
        np.random.normal(p, abs(p) * 0.05 if p != 0 else 0.01, n_samples)
        for p in params
    ]).T

    fig = _new_figure(figsize=(10, 6))
    ax = fig.subplots()
    try:
        curves = []

        for ps in param_samples:
            try:
                with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
                    pdf_values = dist.pdf(x, *ps)
                if not np.isfinite(pdf_values).all() or np.any(pdf_values < 0):
                    continue
                ax.plot(x, pdf_values, color="gray", alpha=0.3, linewidth=1)
                curves.append(pdf_values)
            except Exception:
                continue

        # --- Average curve ---
        if curves:
            # Divide before summing so a finite mean cannot overflow the sum.
            avg_curve = np.sum(np.asarray(curves) / len(curves), axis=0)
            ax.plot(x, avg_curve, color="red", linewidth=2, label=f"{best_model_name} (avg)")
        # Even when sampled parameters are invalid, show the actual histogram.
        ax.hist(data, bins=30, density=True, color="gray", alpha=0.3, label="Data Histogram")
        ax.set_title(f"Best PDF: {best_model_name}", fontsize=16)
        ax.set_xlabel("Value", fontsize=14)
        ax.set_ylabel("Probability Density", fontsize=14)
        if not curves:
            ax.text(0.5, 0.95, 'No finite sampled PDF curves', ha='center', va='top',
                    transform=ax.transAxes)
            record_analysis_issue(f'{best_model_name}: no finite sampled PDF curves.')
        ax.legend()
        try:
            fig.tight_layout()
            if save_path:
                fig.savefig(save_path, dpi=300, bbox_inches="tight")
        except OverflowError as exc:
            # Extreme but finite densities can also overflow Matplotlib's axes
            # or tight bounding box calculations. Do not discard the analysis.
            record_analysis_issue(f'{best_model_name}: PDF chart rendering overflow.', exc)
            ax.clear()
            ax.axis('off')
            ax.text(0.5, 0.5, 'PDF chart unavailable: numerical overflow.\n'
                    'See logs/analysis.log for details.', ha='center', va='center',
                    transform=ax.transAxes)
            if save_path:
                fig.savefig(save_path, dpi=300)

        if show:
            _preview_figure(fig)

    finally:
        fig.clear()


def plot_combined_pdf_curves(folder):
    """Assemble the four completed curve charts once per analysis run."""
    image_files = [
        ("Size", os.path.join(folder, "Size_PDF_Curves.png")),
        ("Aspect", os.path.join(folder, "Aspect_PDF_Curves.png")),
        ("Orientation", os.path.join(folder, "Orientation_PDF_Curves.png")),
        ("Spacing", os.path.join(folder, "Spacing_PDF_Curves.png")),
    ]

    # Check if all 4 exist before creating the combined image
    if all(os.path.exists(p) for _, p in image_files):
        fig = None
        try:
            fig = _new_figure(figsize=(12, 10))
            axes = fig.subplots(2, 2)
            fig.suptitle("Combined PDF Curves (2x2)", fontsize=18)

            for ax, (title, path) in zip(axes.ravel(), image_files):
                img = mpimg.imread(path)
                ax.imshow(img)
                ax.axis("off")
                ax.set_title(title, fontsize=14)

            fig.tight_layout(rect=[0, 0, 1, 0.96])
            combined_path = os.path.join(folder, "Combined_PDF_2x2.png")
            fig.savefig(combined_path, dpi=300, bbox_inches="tight")

            print(f"🎨 Combined 2x2 image created: {combined_path}")

        except Exception as e:
            print(f"⚠️ Failed to generate combined image: {e}")
        finally:
            if fig is not None:
                fig.clear()





def fit_and_plot(impurity_df: pd.DataFrame, spacing_df: pd.DataFrame, name, overlay=False, show=False, progress_signal=None):
    measurement_counts = {}
    size = _finite_measurements(impurity_df["Size"], "Size", measurement_counts)
    aspect = _finite_measurements(impurity_df["Aspect_Ratio"], "Aspect_Ratio", measurement_counts)
    orientation = _finite_measurements(impurity_df["Orientation"], "Orientation", measurement_counts)
    spacing = _finite_measurements(spacing_df["Distance"], "Distance", measurement_counts)

    os.makedirs(PDF_FOLDER, exist_ok=True)

    # Candidate distributions
    candidate_distributions = {
        "gamma": ss.gamma,
        "exponential": ss.expon,
        "chi-square": ss.chi2,
        "cauchy": ss.cauchy,
        "invgauss": ss.invgauss,
        "laplace": ss.laplace,
        "levy": ss.levy,
        "logistic": ss.logistic,
        "lognorm": ss.lognorm,
        "maxwell": ss.maxwell,
        "normal": ss.norm,
        "rayleigh": ss.rayleigh,
        "weibull": ss.weibull_min,
    }

    def compute_aic(prob_data):
        """Fit all candidate distributions, compute AIC, and return weights (probabilities)."""
        results = []
        n = len(prob_data)
        if n == 0:
            return pd.DataFrame(columns=["dist", "aic", "prob"])
        for name, dist in candidate_distributions.items():
            try:
                params = dist.fit(prob_data)
                if not np.isfinite(params).all():
                    continue
                with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
                    logL = np.sum(dist.logpdf(prob_data, *params))
                k = len(params)
                aic = 2 * k - 2 * logL
                if not np.isfinite(aic):
                    record_analysis_issue(f'{name}: excluded fit with non-finite AIC.')
                    continue
                results.append((name, aic))
            except Exception as e:
                continue

        # Convert AIC to model weights (probabilities)
        df = pd.DataFrame(results, columns=["dist", "aic"])
        if df.empty:
            return pd.DataFrame(columns=["dist", "aic", "prob"])
        df = df.sort_values("aic")
        min_aic = df["aic"].min()
        delta_aic = df["aic"] - min_aic
        weights = np.exp(-0.5 * delta_aic)
        weights /= np.sum(weights)
        df["prob"] = weights * 100  # percentage
        df = df[df["prob"] > 0.5]   # only show meaningful fits
        return df

    def plot_conf(ax, df, title):
        if df.empty:
            ax.set_title(title)
            ax.set_ylabel("Model Probability (%)")
            ax.text(0.5, 0.5, "No fit available", ha="center", va="center", transform=ax.transAxes)
            ax.set_ylim(0, 100)
            return
        ax.bar(df["dist"], df["prob"])
        ax.set_title(title)
        ax.set_ylabel("Model Probability (%)")
        ax.set_xticklabels(df["dist"], rotation=45, ha="right")
        ax.set_ylim(0, 100)

    print("==== Starting manual AIC fitting and model comparison ====")
    print("Fitting Size...")
    size_df = compute_aic(size)
    if progress_signal: progress_signal.emit(1)
    print("Fitting Aspect...")
    aspect_df = compute_aic(aspect)
    if progress_signal: progress_signal.emit(2)
    print("Fitting Orientation...")
    orientation_df = compute_aic(orientation)
    if progress_signal: progress_signal.emit(3)
    print("Fitting Spacing...")
    spacing_df = compute_aic(spacing)
    if progress_signal: progress_signal.emit(4)

    plot_best_pdf_curves(size, size_df, save_path=os.path.join(PDF_FOLDER, "Size_PDF_Curves.png"), show=show)
    plot_best_pdf_curves(aspect, aspect_df, save_path=os.path.join(PDF_FOLDER, "Aspect_PDF_Curves.png"), show=show)
    plot_best_pdf_curves(orientation, orientation_df, save_path=os.path.join(PDF_FOLDER, "Orientation_PDF_Curves.png"), show=show)
    plot_best_pdf_curves(spacing, spacing_df, save_path=os.path.join(PDF_FOLDER, "Spacing_PDF_Curves.png"), show=show)

    

    plot_combined_pdf_curves(PDF_FOLDER)

    # Plot results
    fig = _new_figure(figsize=(12, 8))
    ax = fig.subplots(2, 2)
    try:
        plot_conf(ax[0, 0], size_df, "Size Distribution Probabilities")
        if progress_signal: progress_signal.emit(5)
        plot_conf(ax[0, 1], aspect_df, "Aspect Ratio Distribution Probabilities")
        if progress_signal: progress_signal.emit(6)
        plot_conf(ax[1, 0], orientation_df, "Orientation Distribution Probabilities")
        if progress_signal: progress_signal.emit(7)
        plot_conf(ax[1, 1], spacing_df, "Spacing Distribution Probabilities")

        fig.tight_layout()
        fig.savefig(os.path.join(PDF_FOLDER, "combined_PDFs_no_overlay.png")) # combined_PDFs_overlay.png for the overlay (from list) button - delete in this version?
        if show:
            _preview_figure(fig)

    finally:
        fig.clear()

    # Fit all variables
    size_df = compute_aic(size)
    aspect_df = compute_aic(aspect)
    orientation_df = compute_aic(orientation)
    spacing_df = compute_aic(spacing)

    # Get best fits (highest probability)
    best_models = {
        "Size": size_df.iloc[0] if not size_df.empty else None,
        "Aspect": aspect_df.iloc[0] if not aspect_df.empty else None,
        "Orientation": orientation_df.iloc[0] if not orientation_df.empty else None,
        "Spacing": spacing_df.iloc[0] if not spacing_df.empty else None,
    }

    x_points = 1000
    variable_data = {
        "Size": size,
        "Aspect": aspect,
        "Orientation": orientation,
        "Spacing": spacing,
    }

   
    json_file_path = os.path.join(PDF_FOLDER, f"{name}.json")

    saved_data = {}
    for var_name, best_row in best_models.items():
        if best_row is None:
            continue
        dist_name = best_row["dist"]
        dist = candidate_distributions[dist_name]
        data_array = variable_data[var_name]

        # Fit once and generate curve
        params = dist.fit(data_array)
        xmin, xmax = np.min(data_array), np.max(data_array)
        x = np.linspace(xmin, xmax, x_points)
        pdf = dist.pdf(x, *params)
        area = np.trapz(pdf, x)
        if (not np.isfinite(params).all() or not np.isfinite(pdf).all()
                or np.any(pdf < 0) or not np.isfinite(area) or area <= 0):
            record_analysis_issue(f'{var_name}: {dist_name} has no finite normalized PDF; omitted from export.')
            continue
        norm_pdf = pdf / area
        if not np.isfinite(norm_pdf).all():
            record_analysis_issue(f'{var_name}: normalized PDF overflow; omitted from export.')
            continue

        saved_data[var_name] = {
            "distribution": dist_name,
            "probability": float(best_row["prob"]),
            "parameters": [float(p) for p in params],
            "x": x.tolist(),
            "pdf": norm_pdf.tolist(),
        }

    # Write to JSON
    with open(json_file_path, "w") as f:
        json.dump(saved_data, f, indent=4, allow_nan=False)

    if progress_signal: progress_signal.emit(8)
    print(f"Saved best-fit JSON: {json_file_path}")
    print("==== Saved AIC-based model probability plots ====")
    return measurement_counts

    
