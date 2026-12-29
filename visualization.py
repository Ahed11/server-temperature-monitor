"""Графики модели, выборки, квантования и скользящего среднего."""

from pathlib import Path


def plot_signals(buffer, sampled, quantized, filtered, step,
                 output_dir, show=True):
    """Сохранить PNG и, при необходимости, открыть окна Matplotlib."""
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MultipleLocator

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    tb, vb = zip(*buffer)
    ts, vs = zip(*sampled)
    tq, vq = zip(*quantized)
    tf, vf = zip(*filtered)

    overview, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True,
                                  constrained_layout=True)
    overview.suptitle("Модель температурного сигнала и его обработка",
                      fontsize=15, fontweight="bold")
    axes[0].plot(tb, vb, color="#376b9c", label="Модель, 10 Гц")
    axes[0].plot(ts, vs, ".", color="#b04022", markersize=4,
                 label="Выборка, 1 Гц")
    axes[0].set_title("Дискретизация по времени")
    axes[1].plot(tq, vq, ".-", color="#b04022", linewidth=1,
                 markersize=3, label=f"Квантование, {step:g} °C")
    axes[1].plot(tf, vf, color="#217858", linewidth=2,
                 label="Скользящее среднее (SMA, окно 5)")
    axes[1].set_title("Предварительная обработка")
    for ax in axes:
        ax.set_ylabel("Температура, °C")
        ax.legend(loc="upper right")
        ax.grid(alpha=0.25)
        ax.set_xlim(0, 120)
    axes[1].set_xlabel("Время, с")
    overview.savefig(output_dir / "signal_overview.png", dpi=180)

    detail, axes = plt.subplots(2, 1, figsize=(10, 6),
                                constrained_layout=True)
    detail.suptitle("Квантование: температурные уровни и ошибка",
                    fontsize=15, fontweight="bold")
    axes[0].plot(ts[:13], vs[:13], "o-", color="#376b9c",
                 markersize=5, label="До квантования")
    axes[0].plot(tq[:13], vq[:13], "s--", color="#b04022",
                 markersize=5, markerfacecolor="none",
                 label=f"После квантования ({step:g} °C)")
    axes[0].set_title("Фрагмент 0–12 с; уровни через 0,1 °C")
    axes[0].yaxis.set_major_locator(MultipleLocator(2 * step))
    axes[0].yaxis.set_minor_locator(MultipleLocator(step))
    axes[0].grid(axis="y", which="minor", alpha=0.16)
    axes[0].set_ylabel("Температура, °C")
    axes[0].set_xlabel("Время, с")
    axes[0].set_xticks(range(13))
    axes[0].legend(loc="best")
    errors = [q - raw for raw, q in zip(vs, vq)]
    axes[1].plot(tq, errors, ".", color="#b04022", markersize=4,
                 label="Квантованное − выбранное")
    axes[1].axhline(step / 2, color="#555555", linestyle="--",
                    label="Границы ±Δ/2")
    axes[1].axhline(-step / 2, color="#555555", linestyle="--")
    axes[1].axhline(0, color="#777777", linewidth=0.7)
    axes[1].set_xlim(0, 120)
    axes[1].set_ylim(-step * 0.65, step * 0.65)
    axes[1].set_title("Ошибка квантования; пунктир — границы ±Δ/2")
    axes[1].set_ylabel("Ошибка, °C")
    axes[1].set_xlabel("Время, с")
    for ax in axes:
        ax.grid(alpha=0.25)
    detail.savefig(output_dir / "quantization_detail.png", dpi=180)

    if show:
        plt.show()
    else:
        plt.close(overview)
        plt.close(detail)


def plot_history(quantized, filtered, session, output_dir, show=True):
    """График данных, прочитанных и расшифрованных из SQLite."""
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
    ax.plot(*zip(*quantized), ".-", color="#b04022", markersize=3,
            label=f"Квантование, {session['quantization_step']:g} °C")
    ax.plot(*zip(*filtered), color="#217858", linewidth=2,
            label=f"SMA, окно {session['window_size']}")
    ax.set_title(f"Восстановленные из SQLite данные — сеанс {session['id']}")
    ax.set_xlabel("Время, с")
    ax.set_ylabel("Температура, °C")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.savefig(output_dir / f"history_session_{session['id']}.png", dpi=180)
    if show:
        plt.show()
    else:
        plt.close(fig)
