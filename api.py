from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime
import sqlite3
import hashlib
from typing import Optional, List
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import pandas as pd

DB_PATH = "sincerity.db"

app = FastAPI(title="Proof-of-Sincerity API", version="0.1")

templates = Jinja2Templates(directory="templates")


def get_conn():
    return sqlite3.connect(DB_PATH)


# ---------- Pydantic models ----------

class CommitmentCreate(BaseModel):
    commitment_text: str
    declared_confidence_pct: int = Field(ge=0, le=100)
    deadline_datetime: datetime   # send as "2025-11-21T20:30"
    category: str


class CommitmentOut(BaseModel):
    id: str
    timestamp_created: datetime
    commitment_text: str
    declared_confidence_pct: int
    deadline_datetime: datetime
    category: str
    outcome: str
    completion_timestamp: Optional[datetime] = None
    delta_minutes: Optional[int] = None


class OutcomeUpdate(BaseModel):
    outcome: str                    # "achieved", "failed", "partial", "abandoned"
    completion_timestamp: Optional[datetime] = None  # optional; defaults to now if omitted




# ---------- DB helpers ----------

def insert_commitment(data: CommitmentCreate) -> str:
    conn = get_conn()
    cur = conn.cursor()

    timestamp_created = datetime.now()
    # simple id based on current timestamp
    id_ = timestamp_created.strftime("%Y%m%d-%H%M%S")

    payload = f"{id_}|{data.commitment_text}|{data.declared_confidence_pct}|{data.deadline_datetime.isoformat()}|{data.category}"
    commitment_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    cur.execute("""
    INSERT INTO commitments (
        id,
        timestamp_created,
        commitment_text,
        declared_confidence_pct,
        deadline_datetime,
        category,
        outcome,
        completion_timestamp,
        delta_minutes,
        commitment_hash,
        zk_receipt,
        sincerity_score
    ) VALUES (?, ?, ?, ?, ?, ?, 'pending', NULL, NULL, ?, NULL, NULL);
    """, (
        id_,
        timestamp_created.strftime("%Y-%m-%d %H:%M"),
        data.commitment_text,
        data.declared_confidence_pct,
        data.deadline_datetime.strftime("%Y-%m-%d %H:%M"),
        data.category,
        commitment_hash
    ))

    conn.commit()
    conn.close()
    return id_


def fetch_commitment(id_: str) -> Optional[CommitmentOut]:
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, timestamp_created, commitment_text,
               declared_confidence_pct, deadline_datetime,
               category, outcome, completion_timestamp, delta_minutes
        FROM commitments
        WHERE id = ?;
    """, (id_,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return None

    (id_, ts_created, text, conf, deadline, cat,
     outcome, completion_ts, delta) = row

    def parse_dt(s):
        return datetime.strptime(s, "%Y-%m-%d %H:%M") if s else None

    return CommitmentOut(
        id=id_,
        timestamp_created=parse_dt(ts_created),
        commitment_text=text,
        declared_confidence_pct=conf,
        deadline_datetime=parse_dt(deadline),
        category=cat,
        outcome=outcome,
        completion_timestamp=parse_dt(completion_ts) if completion_ts else None,
        delta_minutes=delta
    )


def update_outcome(id_: str, data: OutcomeUpdate):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT deadline_datetime FROM commitments WHERE id = ?", (id_,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Commitment not found")

    deadline_str = row[0]
    deadline_dt = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M")

    completion_dt = data.completion_timestamp or datetime.now()
    delta_minutes = int((completion_dt - deadline_dt).total_seconds() // 60)

    cur.execute("""
        UPDATE commitments
        SET outcome = ?, completion_timestamp = ?, delta_minutes = ?
        WHERE id = ?;
    """, (
        data.outcome.lower(),
        completion_dt.strftime("%Y-%m-%d %H:%M"),
        delta_minutes,
        id_
    ))

    conn.commit()
    conn.close()


def list_pending() -> List[CommitmentOut]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, timestamp_created, commitment_text,
               declared_confidence_pct, deadline_datetime,
               category, outcome, completion_timestamp, delta_minutes
        FROM commitments
        WHERE outcome = 'pending';
    """)
    rows = cur.fetchall()
    conn.close()

    def parse_dt(s):
        return datetime.strptime(s, "%Y-%m-%d %H:%M") if s else None

    results = []
    for row in rows:
        (id_, ts_created, text, conf, deadline, cat,
         outcome, completion_ts, delta) = row
        results.append(CommitmentOut(
            id=id_,
            timestamp_created=parse_dt(ts_created),
            commitment_text=text,
            declared_confidence_pct=conf,
            deadline_datetime=parse_dt(deadline),
            category=cat,
            outcome=outcome,
            completion_timestamp=parse_dt(completion_ts) if completion_ts else None,
            delta_minutes=delta
        ))
    return results


def update_outcome(id_: str, data: OutcomeUpdate):
    conn = get_conn()
    cur = conn.cursor()

    # get the deadline for this commitment
    cur.execute("SELECT deadline_datetime FROM commitments WHERE id = ?", (id_,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Commitment not found")

    deadline_str = row[0]

    # parse stored deadline
    try:
        deadline_dt = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M")
    except ValueError:
        # if it isn't parsable, we can't compute delta
        deadline_dt = None

    # choose completion time: supplied or now
    completion_dt = data.completion_timestamp or datetime.now()

    # compute delta in minutes if possible
    if deadline_dt is not None:
        delta_minutes = int((completion_dt - deadline_dt).total_seconds() // 60)
    else:
        delta_minutes = None

    cur.execute("""
        UPDATE commitments
        SET outcome = ?, completion_timestamp = ?, delta_minutes = ?
        WHERE id = ?;
    """, (
        data.outcome.lower(),
        completion_dt.strftime("%Y-%m-%d %H:%M"),
        delta_minutes,
        id_
    ))

    conn.commit()
    conn.close()


# ---------- API endpoints ----------

@app.post("/commitments", response_model=CommitmentOut)
def create_commitment(data: CommitmentCreate):
    id_ = insert_commitment(data)
    commit = fetch_commitment(id_)
    return commit


@app.get("/commitments/{id_}", response_model=CommitmentOut)
def get_commitment(id_: str):
    commit = fetch_commitment(id_)
    if not commit:
        raise HTTPException(status_code=404, detail="Commitment not found")
    return commit


@app.post("/commitments/{id_}/outcome")
def set_outcome(id_: str, data: OutcomeUpdate):
    update_outcome(id_, data)
    return {"status": "updated"}


@app.get("/commitments/pending", response_model=list[CommitmentOut])
def get_pending():
    return list_pending()

@app.get("/form", response_class=HTMLResponse)
def get_commitment_form(request: Request):
    return templates.TemplateResponse(
        "commitment_form.html",
        {"request": request, "message": None}
    )


@app.post("/form", response_class=HTMLResponse)
def post_commitment_form(
    request: Request,
    commitment_text: str = Form(...),
    declared_confidence_pct: int = Form(...),
    deadline_datetime: str = Form(...),
    category: str = Form("general"),
):
    # convert HTML datetime-local string (e.g. "2025-11-22T16:30")
    deadline_dt = datetime.fromisoformat(deadline_datetime)

    # ✅ create a CommitmentCreate object
    data = CommitmentCreate(
        commitment_text=commitment_text,
        declared_confidence_pct=declared_confidence_pct,
        deadline_datetime=deadline_dt,
        category=category,
    )

    # ✅ call the existing helper that expects `data`
    id_ = insert_commitment(data)

    message = f"Commitment created with id {id_}"
    return templates.TemplateResponse(
        "commitment_form.html",
        {"request": request, "message": message},
    )


@app.get("/outcome", response_class=HTMLResponse)
def get_outcome_form(request: Request):
    return templates.TemplateResponse(
        "outcome_form.html",
        {"request": request, "message": None, "error": None}
    )


@app.post("/outcome", response_class=HTMLResponse)
def post_outcome_form(
    request: Request,
    id_: str = Form(...),
    outcome: str = Form(...),
    completion_timestamp: str = Form(None),
):
    from datetime import datetime

    # parse completion time if provided
    ts = None
    if completion_timestamp:
        try:
            ts = datetime.fromisoformat(completion_timestamp)
        except ValueError:
            return templates.TemplateResponse(
                "outcome_form.html",
                {
                    "request": request,
                    "message": None,
                    "error": "Invalid completion timestamp format."
                }
            )

    # build OutcomeUpdate model and call update_outcome
    try:
        data = OutcomeUpdate(outcome=outcome, completion_timestamp=ts)
        update_outcome(id_, data)
    except HTTPException as e:
        return templates.TemplateResponse(
            "outcome_form.html",
            {
                "request": request,
                "message": None,
                "error": f"Error: {e.detail}"
            }
        )

    message = f"Outcome updated for commitment {id_}"
    return templates.TemplateResponse(
        "outcome_form.html",
        {"request": request, "message": message, "error": None}
    )
@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    """
    Simple dashboard:
    - overall counts
    - success rate
    - avg delta for achieved
    - table of all commitments
    """

    conn = get_conn()
    try:
        df = pd.read_sql_query(
            """
            SELECT
                id,
                timestamp_created,
                commitment_text,
                declared_confidence_pct,
                deadline_datetime,
                category,
                outcome,
                completion_timestamp,
                delta_minutes
            FROM commitments
            ORDER BY timestamp_created DESC
            """,
            conn,
        )
    finally:
        conn.close()

    if df.empty:
        total = 0
        achieved = failed = pending = 0
        success_rate = None
        avg_delta = None
        commitments = []
    else:
        total = len(df)

        achieved = (df["outcome"] == "achieved").sum()
        failed   = (df["outcome"] == "failed").sum()
        pending  = (df["outcome"] == "pending").sum()

        if achieved + failed > 0:
            success_rate = round(achieved / (achieved + failed) * 100, 1)
        else:
            success_rate = None

        achieved_rows = df[df["outcome"] == "achieved"]
        if not achieved_rows.empty:
            avg_delta = achieved_rows["delta_minutes"].dropna().mean()
            avg_delta = round(avg_delta, 1)
        else:
            avg_delta = None

        commitments = df.to_dict(orient="records")

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "total": total,
            "achieved": achieved,
            "failed": failed,
            "pending": pending,
            "success_rate": success_rate,
            "avg_delta": avg_delta,
            "commitments": commitments,
        },
    )

@app.post("/admin/cleanup-duplicates")
def cleanup_dupes():
    delete_duplicates()
    return {"status": "duplicates removed"}