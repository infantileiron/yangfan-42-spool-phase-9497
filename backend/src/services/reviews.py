from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.config.settings import Session
from src.constants.workflow import Decision, Stage
from src.models.review import Review
from src.schemas.resources import review_view
from src.services import runs
from src.services.audit import record


def lookup(db, run_id):
    return db.scalar(select(Review).where(Review.run_id == run_id))


def list_reviews():
    with Session() as db:
        return [review_view(review) for review in db.scalars(select(Review).order_by(Review.created_at.desc()))]


def sign(run_id, body, reviewer):
    with Session.begin() as db:
        run = runs.require(db, run_id)
        if run.status != Stage.SUCCEEDED.value:
            raise HTTPException(409, "计算成功后才能签审。")
        if lookup(db, run_id) is not None:
            raise HTTPException(409, "此计算单已有交接决定。")
        valid = {row["sample_id"] for row in run.result["rows"]}
        samples = list(dict.fromkeys(body.samples))
        if set(samples) - valid:
            raise HTTPException(422, "签审样本不属于这次计算。")
        if body.decision == Decision.APPROVE and not samples:
            raise HTTPException(422, "签发至少需要勾选一条结果。")
        if body.decision == Decision.APPROVE:
            # 只有达到签发门槛（待签复验窗口）的绕线架才能签发交接；
            # 故障组/重采基准的架子必须退回或继续复验，不能随单签发。
            decisions = {row["sample_id"]: row.get("decision") for row in run.result["rows"]}
            blocked = [sample for sample in samples if decisions.get(sample) != "待签复验窗口"]
            if blocked:
                raise HTTPException(
                    422,
                    f"以下绕线架未达签发门槛，不能签发交接：{', '.join(blocked)}。"
                    "请将确有偏移的批次交故障组复验，或退回重采基准。",
                )
        review = Review(run_id=run_id, decision=body.decision.value, samples=samples, note=body.note, reviewer=reviewer)
        db.add(review)
        record(db, reviewer, f"review_{body.decision.value}", run_id)
        try:
            db.flush()
        except IntegrityError as exc:
            raise HTTPException(409, "此计算单已有交接决定。") from exc
        return review_view(review)
