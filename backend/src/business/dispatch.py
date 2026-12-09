from .windows import coverage

MIN_HOLDOUT = 0.65
# 单上的窗口概率（参考批标定）与各复验批平均命中之间允许的最大偏差（百分点）。
MAX_COVERAGE_SHIFT = 0.05
MIN_BATCH_RATE = 0.5


def frame_card(frame, batches, windows, model):
    mass = sum(window.mass for window in windows)
    model_mass = sum(window.kde_mass for window in windows)
    total = sum(len(batch.angles) for batch in batches)
    checks = [{
        "batch": batch.batch, "size": len(batch.angles),
        "coverage": coverage(batch.angles, windows),
    } for batch in batches]
    blind = sum(item["coverage"] * item["size"] for item in checks) / total
    # 各复验批命中率的等权平均（“各批平均命中”），与按测次加权的总体命中率并列留痕。
    batch_hit_mean = sum(item["coverage"] for item in checks) / len(checks) if checks else 0.0
    fault_batches = [item["batch"] for item in checks if item["coverage"] < MIN_BATCH_RATE]
    if not windows:
        action, reason = "重采基准", "参考组未发现达标相位窗口"
    elif blind < MIN_HOLDOUT or min(item["coverage"] for item in checks) < MIN_BATCH_RATE:
        action, reason = "复验故障组", "独立复验总体或单批命中不足，偏移批交故障组"
    elif abs(blind - mass) > MAX_COVERAGE_SHIFT:
        action, reason = "复验故障组", "窗口概率与各批复验平均命中相差超过 5 个百分点"
    else:
        action, reason = "待签复验窗口", "总命中、单批命中及概率校准（≤5 个百分点）均达标"
    primary = windows[0] if windows else None
    row = {
        "sample_id": frame, "windows": len(windows), "mass": round(mass, 6),
        "model_mass": round(model_mass, 6),
        "blind_share": round(blind, 6), "batch_hit_mean": round(batch_hit_mean, 6),
        "blind_count": total,
        "primary_center": primary.center if primary else None,
        "primary_wraps": primary.wraps if primary else False,
        "fault_batches": fault_batches,
        "decision": action, "reason": reason,
    }
    card = {
        **row,
        "windows_detail": [window.report() for window in windows],
        "by_batch": [{**item, "coverage": round(item["coverage"], 6)} for item in checks],
        "phase_grid": [
            {"phase_deg": angle, "density_per_radian": round(float(model.pdf(angle)), 6)}
            for angle in range(0, 360, 10)
        ],
    }
    return row, card
