from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class ReelRun:
    batch: str
    angles: tuple[float, ...]


def group_angles(rows):
    grouped = {}
    by_frame = defaultdict(lambda: {"参考": [], "复验": []})
    for row in sorted(rows, key=lambda item: item["sample_id"]):
        batch = row["batch"]
        frame, split = row["frame"], row["split"]
        settings, angles = grouped.setdefault(batch, ((frame, split), []))
        if settings != (frame, split):
            raise ValueError(f"批号 {batch} 同时跨绕线架或跨参考与复验分组。")
        angles.append(row["phase_deg"] % 360)
    for batch, ((frame, split), angles) in sorted(grouped.items()):
        by_frame[frame][split].append(ReelRun(batch, tuple(angles)))
    for frame, groups in by_frame.items():
        # 班次口径：每台至少两条参考批与两条复验批；最小的台合计 48 条测次。
        # 计数下限只拦截空组/口径残缺，统计门槛（总命中、单批命中、概率校准）
        # 由 dispatch.frame_card 判定，数据偏小但口径成立时仍产出可核查的结果。
        for label, min_batches, min_points in (("参考", 2, 12), ("复验", 2, 8)):
            batches = groups[label]
            total_points = sum(len(batch.angles) for batch in batches)
            if len(batches) < min_batches or total_points < min_points:
                raise ValueError(
                    f"{frame} 的{label}组至少需要 {min_batches} 批、{min_points} 条角度测次。"
                )
    return by_frame
