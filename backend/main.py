from fastapi import FastAPI, Request, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import os
from typing import Dict, List
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from models import Base, User


# --- Database setup ---
SQLALCHEMY_DATABASE_URL = f"sqlite:///./users.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()
# --- Data setup ---
# In-memory questions mapping: email (lowercase) -> list[str]
questions_data: Dict[str, List[str]] = {}

# --- User endpoints ---
from fastapi import status

class UserCreate(BaseModel):
    email: str

@app.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    new_user = User(email=user.email)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"id": new_user.id, "email": new_user.email}

@app.get("/users/{email}")
def get_user(email: str, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == email).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"id": db_user.id, "email": db_user.email}

# Allow React frontend to call API
app.add_middleware(
    CORSMiddleware,
    # explicit dev origins to avoid wildcard + credentials conflict
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Data setup ---
BASE_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DATA_FILE = os.path.join(DATA_DIR, "questions.csv")
RESPONSES_FILE = os.path.join(DATA_DIR, "responses.csv")
# Optional authoritative source CSV at repository root (user-provided file)
SOURCE_CSV = os.path.join(PROJECT_ROOT, "formmakertest.csv")

# In-memory questions mapping: email (lowercase) -> list[str]
questions_data: Dict[str, List[str]] = {}

# Example spreadsheet format:
# Column A: Email
# Column B: optional (ignored) or number of questions
# Column C+: Questions


@app.get("/questions/{email}")
def get_questions(email: str):
    # Use in-memory mapping; if empty, try loading from source CSV
    if not questions_data:
        load_questions_from_source()

    q = questions_data.get(email.lower(), [])
    return {"email": email, "questions": q}


class Submission(BaseModel):
    email: str
    answers: dict


@app.post("/submit")
def submit_answers(data: Submission):
    email = data.email
    answers = data.answers

    records = [{"email": email, "question": q, "answer": a} for q, a in answers.items()]
    df_new = pd.DataFrame(records)

    # Append to responses.csv
    if os.path.exists(RESPONSES_FILE):
        df_old = pd.read_csv(RESPONSES_FILE)
        df_all = pd.concat([df_old, df_new], ignore_index=True)
    else:
        df_all = df_new

    df_all.to_csv(RESPONSES_FILE, index=False)
    return {"status": "ok"}


@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    """Accepts an uploaded CSV or Excel file and writes to `data/questions.csv` in canonical format.

    The canonical CSV will have headers: Email, Q1, Q2, Q3,...
    """
    # We'll still keep upload functionality, but move normalization helpers to module-level
    from io import BytesIO, StringIO
    import re

    def split_full_list(cell: str):
        if cell is None:
            return []
        s = str(cell)
        if '\n' in s:
            parts = [p.strip() for p in s.split('\n') if p.strip()]
        else:
            parts = [p.strip() for p in re.split(r";|\||,", s) if p.strip()]
        return parts

    def normalize_and_write(raw_df: pd.DataFrame):
        # same normalization logic used elsewhere; returns canonical dataframe
        df = raw_df.copy()
        cols_lower = [str(c).lower() for c in df.columns]
        has_email_col = any('email' in c for c in cols_lower)
        if not has_email_col:
            df.columns = [str(i) for i in range(len(df.columns))]
            cols_lower = [str(c).lower() for c in df.columns]

        if has_email_col:
            email_idx = next(i for i, c in enumerate(cols_lower) if 'email' in c)
        else:
            email_idx = 0

        full_idx = email_idx + 1 if email_idx + 1 < df.shape[1] else None

        questions_per_row = []
        max_q = 0
        for _, row in df.iterrows():
            try:
                email = row.iloc[email_idx]
            except Exception:
                email = None

            qs = []
            if full_idx is not None:
                try:
                    full_val = row.iloc[full_idx]
                except Exception:
                    full_val = None
                if pd.notna(full_val) and str(full_val).strip():
                    qs.extend(split_full_list(full_val))

            start_q = (full_idx + 1) if full_idx is not None else (email_idx + 1)
            if start_q < df.shape[1]:
                for val in row.iloc[start_q:]:
                    if pd.notna(val) and str(val).strip():
                        qs.append(str(val).strip())

            # dedupe
            seen = set()
            qs_unique = []
            for q in qs:
                if q not in seen:
                    seen.add(q)
                    qs_unique.append(q)

            questions_per_row.append({'email': email, 'questions': qs_unique})
            if len(qs_unique) > max_q:
                max_q = len(qs_unique)

        cols = ['Email'] + [f'Q{i+1}' for i in range(max_q)]
        canonical_rows = []
        for item in questions_per_row:
            email = item['email']
            qs = item['questions']
            row_dict = {'Email': email}
            for j in range(max_q):
                row_dict[f'Q{j+1}'] = qs[j] if j < len(qs) else ''
            canonical_rows.append(row_dict)

        canonical_df = pd.DataFrame(canonical_rows, columns=cols)
        canonical_df.to_csv(DATA_FILE, index=False)
        return canonical_df

    filename = (file.filename or "uploaded")
    try:
        raw = file.file.read()
        try:
            file.file.seek(0)
        except Exception:
            pass

        if filename.lower().endswith('.csv') or filename.lower().endswith('.txt'):
            text = raw.decode('utf-8', errors='replace')
            try:
                df = pd.read_csv(StringIO(text))
                if not any('email' in str(c).lower() for c in df.columns):
                    df = pd.read_csv(StringIO(text), header=None)
            except Exception:
                df = pd.read_csv(StringIO(text), header=None)
            canonical = normalize_and_write(df)
        else:
            bio = BytesIO(raw)
            try:
                df = pd.read_excel(bio)
                if not any('email' in str(c).lower() for c in df.columns):
                    bio.seek(0)
                    df = pd.read_excel(bio, header=None)
            except Exception:
                bio.seek(0)
                df = pd.read_excel(bio, header=None)
            canonical = normalize_and_write(df)

        # after writing canonical file, also refresh in-memory mapping
        load_questions_from_source()
        return {"status": "ok", "filename": filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def load_questions_from_source() -> None:
    """Load questions into the in-memory `questions_data` mapping from SOURCE_CSV if it exists,
    otherwise from DATA_FILE if present.
    The source follows your format where column A = email, column B = full list (newlines or separators),
    columns C+ are individual questions.
    """
    global questions_data
    questions_data = {}

    path = SOURCE_CSV if os.path.exists(SOURCE_CSV) else (DATA_FILE if os.path.exists(DATA_FILE) else None)
    if path is None:
        return

    try:
        # try reading with header, fallback to header=None
        try:
            df = pd.read_csv(path)
        except Exception:
            df = pd.read_csv(path, header=None)

        cols_lower = [str(c).lower() for c in df.columns]
        has_email_col = any('email' in c for c in cols_lower)
        if has_email_col:
            email_idx = next(i for i, c in enumerate(cols_lower) if 'email' in c)
        else:
            email_idx = 0
        full_idx = email_idx + 1 if email_idx + 1 < df.shape[1] else None

        def split_full_list(cell: str):
            if cell is None:
                return []
            s = str(cell)
            if '\n' in s:
                return [p.strip() for p in s.split('\n') if p.strip()]
            import re
            return [p.strip() for p in re.split(r";|\||,", s) if p.strip()]

        for _, row in df.iterrows():
            try:
                email = str(row.iloc[email_idx]).strip()
            except Exception:
                continue
            if not email or email.lower() == 'nan':
                continue

            qs = []
            if full_idx is not None and full_idx < df.shape[1]:
                try:
                    full_val = row.iloc[full_idx]
                except Exception:
                    full_val = None
                if pd.notna(full_val) and str(full_val).strip():
                    qs.extend(split_full_list(full_val))

            start_q = (full_idx + 1) if full_idx is not None else (email_idx + 1)
            if start_q < df.shape[1]:
                for val in row.iloc[start_q:]:
                    if pd.notna(val) and str(val).strip():
                        qs.append(str(val).strip())

            # dedupe preserving order
            seen = set()
            qs_unique = []
            for q in qs:
                if q not in seen:
                    seen.add(q)
                    qs_unique.append(q)

            questions_data[email.lower()] = qs_unique
    except Exception:
        # don't crash on load errors; keep questions_data empty
        questions_data = {}


@app.get('/reload')
def reload_source():
    load_questions_from_source()
    return {"status": "reloaded", "emails": list(questions_data.keys())}


# Backwards-compatible endpoints (keeps frontend working without changes)
@app.get('/get_questions')
def get_questions_query(email: str):
    if not questions_data:
        load_questions_from_source()
    q = questions_data.get(email.lower(), [])
    return {"email": email, "questions": q}


@app.post('/submit_answers')
def submit_answers_legacy(data: Submission):
    # reuse existing submit logic
    return submit_answers(data)


@app.on_event('startup')
def startup_load():
    load_questions_from_source()
