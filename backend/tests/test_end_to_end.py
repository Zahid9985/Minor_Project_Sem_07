import os
from pathlib import Path
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_university_papers.db"
os.environ["STORAGE_DIR"] = "storage_test"

from app.db import session as db_session
from app.db.seed import seed_demo_data
from app.main import app


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def client():
    db_file = Path("test_university_papers.db")
    if db_file.exists():
        db_file.unlink()
    await db_session.initialize_database()
    async with db_session.AsyncSessionLocal() as session:
        await seed_demo_data(session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await db_session.engine.dispose()
    if db_file.exists():
        db_file.unlink()


@pytest.mark.asyncio(loop_scope="module")
async def test_full_academic_pipeline(client: AsyncClient):
    # 1. Login as Faculty
    login_res = await client.post(
        "/auth/login",
        json={"email": "faculty@university.edu", "password": "faculty123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Verify Courses, COs, Units seeded
    courses = (await client.get("/courses")).json()
    assert len(courses) >= 2
    cs501 = next(c for c in courses if c["course_code"] == "CS501")
    cos = (await client.get(f"/courses/{cs501['id']}/outcomes")).json()
    units = (await client.get(f"/courses/{cs501['id']}/units")).json()
    assert len(cos) == 4
    assert len(units) == 4

    # 3. Validate Invalid Syllabus question (photovoltaic cell)
    questions = (await client.get(f"/questions?course_id={cs501['id']}")).json()
    pv_q = next(q for q in questions if "photovoltaic" in q["question_text"].lower())
    val_pv = await client.post(f"/validation/question/{pv_q['id']}", headers=headers)
    assert val_pv.status_code == 200
    pv_report = val_pv.json()
    assert pv_report["valid"] is False
    assert pv_report["syllabus_relevant"] is False

    # 4. Validate Bloom Mismatch question (Design a database schema declared as Apply)
    bloom_q = next(q for q in questions if "hospital management" in q["question_text"].lower())
    val_bloom = await client.post(f"/validation/question/{bloom_q['id']}", headers=headers)
    assert val_bloom.status_code == 200
    bloom_report = val_bloom.json()
    assert bloom_report["valid"] is False
    assert bloom_report["detected_bloom"] == "Create"

    # 5. AI Regeneration produces validated alternatives
    regen_res = await client.post(
        f"/validation/regenerate/{pv_q['id']}",
        json={"count": 3},
        headers=headers,
    )
    assert regen_res.status_code == 200
    candidates = regen_res.json()["candidates"]
    assert len(candidates) == 3

    # 6. Accept AI Correction & verify version increments
    accept_res = await client.post(
        f"/validation/accept-correction/{pv_q['id']}",
        json={"question_text": candidates[0]["question_text"], "change_reason": "AI_Suggested"},
        headers=headers,
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["version"] == 2

    # 7. Duplicate Detection (Exact + Semantic BFS scan)
    dup_scan = await client.get(f"/validation/duplicates/scan/{cs501['id']}")
    assert dup_scan.status_code == 200
    matches = dup_scan.json()["matches"]
    assert any(m["kind"] == "semantic" for m in matches)

    # 8. Blueprint total validation rejects mismatch
    bad_bp = await client.post(
        "/blueprints",
        json={
            "course_id": cs501["id"],
            "title": "Mismatch Pattern",
            "exam_type": "Midterm",
            "total_marks": 50,
            "duration_minutes": 90,
            "structure": {
                "sections": [
                    {"name": "Part A", "question_count": 5, "marks_per_question": 2}
                ]
            },
        },
        headers=headers,
    )
    assert bad_bp.status_code == 422

    # 9. Generate Paper from Seeded 70-Mark Blueprint
    bps = (await client.get(f"/blueprints?course_id={cs501['id']}")).json()
    assert len(bps) >= 1
    gen_res = await client.post(
        "/papers/generate",
        json={
            "course_id": cs501["id"],
            "blueprint_id": bps[0]["id"],
            "academic_year": "2026-27",
        },
        headers=headers,
    )
    assert gen_res.status_code == 201
    paper = gen_res.json()
    assert len(paper["items"]) == 14
    assert paper["validation_summary"]["total_marks"]["actual"] == 70
    assert paper["validation_summary"]["ready"] is True

    # 10. Finalize Paper -> Generates DOCX & PDF
    fin_res = await client.post(f"/papers/{paper['id']}/finalize", headers=headers)
    assert fin_res.status_code == 200
    final_paper = fin_res.json()
    assert final_paper["status"] == "Finalized"
    assert final_paper["docx_path"] is not None
    assert final_paper["pdf_path"] is not None

    # 11. Download DOCX & PDF bytes
    docx_dl = await client.get(f"/papers/{paper['id']}/download/docx")
    pdf_dl = await client.get(f"/papers/{paper['id']}/download/pdf")
    assert docx_dl.status_code == 200
    assert len(docx_dl.content) > 2000
    assert pdf_dl.status_code == 200
    assert pdf_dl.content[:4] == b"%PDF"
