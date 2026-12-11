from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.entities import (
    AuditLog,
    Course,
    CourseOutcome,
    PaperBlueprint,
    PaperTemplate,
    Question,
    QuestionVersion,
    SystemSetting,
    Unit,
    User,
)
from app.models.enums import (
    BloomLevel,
    Difficulty,
    QuestionStatus,
    QuestionType,
    UserRole,
)
from app.services.embedding_service import compute_local_embedding


async def seed_demo_data(db: AsyncSession) -> None:
    count = await db.scalar(select(func.count(User.id)))
    if count and count > 0:
        return

    # 1. Users (Admin, Faculty, Reviewer)
    admin = User(
        name="Dr. Eleanor Vance",
        email="admin@university.edu",
        password_hash=hash_password("admin123"),
        role=UserRole.admin,
        department="Controller of Examinations",
    )
    faculty = User(
        name="Prof. Aarav Mehta",
        email="faculty@university.edu",
        password_hash=hash_password("faculty123"),
        role=UserRole.faculty,
        department="Computer Science & Engineering",
    )
    reviewer = User(
        name="Dr. Kavita Iyer",
        email="reviewer@university.edu",
        password_hash=hash_password("reviewer123"),
        role=UserRole.reviewer,
        department="IQAC Academic Audit Board",
    )
    db.add_all([admin, faculty, reviewer])
    await db.flush()

    # 2. Default AI System Settings
    db.add(
        SystemSetting(
            key="ai_config",
            value={
                "ai_provider_mode": "auto",
                "duplicate_similarity_threshold": 0.85,
                "openai_model": "gpt-4o-mini",
                "gemini_model": "gemini-2.0-flash",
            },
        )
    )

    # 3. Default University Template
    db.add(
        PaperTemplate(
            name="Standard University End Semester Format",
            university_name="SYNAPSE INSTITUTE OF TECHNOLOGY",
            university_subtitle="Autonomous University Examination Cell • NAAC A+ Accredited",
            exam_name="END SEMESTER EXAMINATION",
            header_text="B.Tech Examination • Academic Year 2026-27",
            footer_text="Confidential — University Examination Cell",
            instructions=[
                "All sections (Part A, Part B, and Part C) are compulsory.",
                "Figures to the right indicate full marks.",
                "Illustrate your answers with neat diagrams, state-space trees, or pseudocode wherever applicable.",
                "Assume suitable data wherever necessary and mention it explicitly.",
            ],
            show_page_numbers=True,
            show_co_bloom=True,
            is_default=True,
            created_by=admin.id,
        )
    )

    # 4. Courses
    cs501 = Course(
        course_code="CS501",
        course_name="Artificial Intelligence",
        programme="B.Tech CSE",
        semester=5,
        academic_year="2026-27",
        department="Computer Science & Engineering",
        credits=4,
        exam_type="End Semester Examination",
        total_marks=70,
        duration_minutes=180,
        created_by=admin.id,
    )
    cs502 = Course(
        course_code="CS502",
        course_name="Database Management Systems",
        programme="B.Tech CSE",
        semester=5,
        academic_year="2026-27",
        department="Computer Science & Engineering",
        credits=4,
        exam_type="End Semester Examination",
        total_marks=70,
        duration_minutes=180,
        created_by=admin.id,
    )
    db.add_all([cs501, cs502])
    await db.flush()

    # CS501 Course Outcomes
    cos_501 = [
        CourseOutcome(course_id=cs501.id, co_code="CO1", description="Explain fundamental concepts of artificial intelligence and intelligent agents."),
        CourseOutcome(course_id=cs501.id, co_code="CO2", description="Apply uninformed and heuristic search techniques to solve state-space problems."),
        CourseOutcome(course_id=cs501.id, co_code="CO3", description="Analyze machine learning algorithms, search complexity, and classification models."),
        CourseOutcome(course_id=cs501.id, co_code="CO4", description="Design AI-based solutions and neural architectures for practical applications."),
    ]
    db.add_all(cos_501)

    # CS501 Units
    units_501 = [
        Unit(
            course_id=cs501.id,
            unit_number=1,
            unit_title="Introduction to AI & Intelligent Agents",
            topics=["History of AI", "Intelligent Agents", "PEAS Representation", "Problem Formulation", "State Space"],
        ),
        Unit(
            course_id=cs501.id,
            unit_number=2,
            unit_title="Searching Algorithms",
            topics=["BFS", "DFS", "Uniform Cost Search", "A* Search", "Heuristic Functions", "Adversarial Search", "Alpha-Beta Pruning"],
        ),
        Unit(
            course_id=cs501.id,
            unit_number=3,
            unit_title="Machine Learning Foundations",
            topics=["Supervised Learning", "Classification", "Regression", "Decision Trees", "Overfitting", "Cross Validation"],
        ),
        Unit(
            course_id=cs501.id,
            unit_number=4,
            unit_title="Neural Networks & Knowledge Representation",
            topics=["Perceptron", "Backpropagation", "Neural Network Architecture", "First-Order Logic", "Bayesian Networks"],
        ),
    ]
    db.add_all(units_501)

    # CS502 Outcomes & Units
    cos_502 = [
        CourseOutcome(course_id=cs502.id, co_code="CO1", description="Explain relational database models, ER diagrams, and normalization principles."),
        CourseOutcome(course_id=cs502.id, co_code="CO2", description="Apply SQL queries and relational algebra to retrieve and manipulate data."),
        CourseOutcome(course_id=cs502.id, co_code="CO3", description="Analyze transaction schedules, ACID properties, and concurrency control protocols."),
        CourseOutcome(course_id=cs502.id, co_code="CO4", description="Design normalized database schemas for enterprise applications."),
    ]
    units_502 = [
        Unit(course_id=cs502.id, unit_number=1, unit_title="ER Modeling & Relational Model", topics=["ER Diagrams", "Keys", "Relational Algebra", "SQL"]),
        Unit(course_id=cs502.id, unit_number=2, unit_title="Normalization & Schema Design", topics=["Functional Dependencies", "1NF", "2NF", "3NF", "BCNF"]),
        Unit(course_id=cs502.id, unit_number=3, unit_title="Transactions & Concurrency Control", topics=["ACID Properties", "Serializability", "Two-Phase Locking", "Deadlock"]),
    ]
    db.add_all(cos_502 + units_502)
    await db.flush()

    co_map = {co.co_code: co for co in cos_501}
    unit_map = {u.unit_number: u for u in units_501}

    # 5. Seed CS501 Question Bank (Approved + Demo Invalid + Demo Duplicate!)
    seed_questions = [
        # Part A: 2-mark questions (Remember / Understand) - 6 approved
        (1, "CO1", "Intelligent Agents", "Define an intelligent agent and state the four components of a PEAS description.", 2, QuestionType.Short, BloomLevel.Remember, Difficulty.Easy, QuestionStatus.Approved, "QG-1001"),
        (1, "CO1", "Problem Formulation", "Explain the difference between fully observable and partially observable environments in AI.", 2, QuestionType.Short, BloomLevel.Understand, Difficulty.Easy, QuestionStatus.Approved, None),
        (2, "CO2", "BFS", "List the data structures used by Breadth First Search and Depth First Search for frontier management.", 2, QuestionType.Short, BloomLevel.Remember, Difficulty.Easy, QuestionStatus.Approved, None),
        (2, "CO2", "Heuristic Functions", "Define an admissible heuristic function in the context of A* search.", 2, QuestionType.Short, BloomLevel.Remember, Difficulty.Easy, QuestionStatus.Approved, None),
        (3, "CO3", "Overfitting", "Explain what overfitting means in supervised machine learning models.", 2, QuestionType.Short, BloomLevel.Understand, Difficulty.Easy, QuestionStatus.Approved, None),
        (4, "CO4", "Perceptron", "State the role of an activation function in an artificial neural network.", 2, QuestionType.Short, BloomLevel.Remember, Difficulty.Easy, QuestionStatus.Approved, None),

        # Part B: 5-mark questions (Understand / Apply / Analyze) - 7 approved
        (1, "CO1", "State Space", "Explain problem formulation in state-space search using the 8-puzzle problem with initial state, actions, transition model, and goal test.", 5, QuestionType.Descriptive, BloomLevel.Understand, Difficulty.Medium, QuestionStatus.Approved, None),
        (2, "CO2", "BFS", "Explain the working of Breadth First Search with a step-by-step traversal example on a graph.", 5, QuestionType.Descriptive, BloomLevel.Understand, Difficulty.Medium, QuestionStatus.Approved, "QG-1023"),
        (2, "CO2", "A* Search", "Demonstrate how the A* search algorithm finds the shortest path using f(n) = g(n) + h(n) on a weighted graph.", 5, QuestionType.Numerical, BloomLevel.Apply, Difficulty.Medium, QuestionStatus.Approved, None),
        (2, "CO2", "BFS", "Analyze the time complexity and space complexity of BFS and DFS in terms of branching factor and depth.", 5, QuestionType.Descriptive, BloomLevel.Analyze, Difficulty.Medium, QuestionStatus.Approved, None),
        (3, "CO3", "Decision Trees", "Demonstrate how information gain and entropy are calculated to select the root attribute in a Decision Tree.", 5, QuestionType.Numerical, BloomLevel.Apply, Difficulty.Medium, QuestionStatus.Approved, None),
        (3, "CO3", "Classification", "Compare linear regression and logistic regression with respect to output space, loss function, and decision boundary.", 5, QuestionType.Descriptive, BloomLevel.Analyze, Difficulty.Medium, QuestionStatus.Approved, None),
        (4, "CO4", "Bayesian Networks", "Solve the conditional probability of a query node in a two-level Bayesian Network using Bayes theorem.", 5, QuestionType.Numerical, BloomLevel.Apply, Difficulty.Medium, QuestionStatus.Approved, None),

        # Part C: 10-mark questions (Analyze / Evaluate / Create) - 4 approved
        (2, "CO2", "Alpha-Beta Pruning", "Analyze minimax game trees with alpha-beta pruning and demonstrate how branch pruning improves search efficiency on a 3-ply game tree.", 10, QuestionType.Descriptive, BloomLevel.Analyze, Difficulty.Hard, QuestionStatus.Approved, None),
        (3, "CO3", "Cross Validation", "Evaluate the effectiveness of k-fold cross-validation, precision-recall curves, and confusion matrices for imbalanced classification datasets.", 10, QuestionType.Descriptive, BloomLevel.Evaluate, Difficulty.Hard, QuestionStatus.Approved, None),
        (4, "CO4", "Neural Network Architecture", "Design a multi-layer neural network architecture for handwritten digit recognition, specifying input encoding, hidden layers, backpropagation updates, and regularization.", 10, QuestionType.Descriptive, BloomLevel.Create, Difficulty.Hard, QuestionStatus.Approved, None),
        (1, "CO1", "Intelligent Agents", "Design a goal-based autonomous warehouse routing agent specifying its PEAS environment, state representation, and search strategy.", 10, QuestionType.Descriptive, BloomLevel.Create, Difficulty.Hard, QuestionStatus.Approved, None),

        # Demonstration Cases from Section 23 of DOCX:
        # 1) Invalid Syllabus Relevance question (Section 7.1)
        (2, "CO2", "Searching Algorithms", "Explain the working principle of a photovoltaic cell.", 5, QuestionType.Descriptive, BloomLevel.Understand, Difficulty.Medium, QuestionStatus.Invalid, None),
        # 2) Invalid Bloom Mismatch question (Section 7.3)
        (4, "CO4", "Neural Network Architecture", "Design a database schema for a hospital management system.", 5, QuestionType.Descriptive, BloomLevel.Apply, Difficulty.Medium, QuestionStatus.Invalid, None),
        # 3) Draft Semantic Duplicate question (Section 12)
        (2, "CO2", "BFS", "Describe how Breadth First Search operates.", 5, QuestionType.Descriptive, BloomLevel.Understand, Difficulty.Medium, QuestionStatus.Draft, "QG-1023"),
    ]

    for idx, (u_num, co_code, topic, text, marks, qtype, bloom, diff, status_val, group_id) in enumerate(seed_questions):
        report = None
        if status_val == QuestionStatus.Approved:
            report = {
                "valid": True,
                "detected_bloom": bloom.value,
                "confidence": 0.94,
                "syllabus_relevant": True,
                "co_aligned": True,
                "checks": {
                    "grammar": True,
                    "syllabus_relevance": True,
                    "co_alignment": True,
                    "bloom_alignment": True,
                    "difficulty": True,
                    "marks_suitability": True,
                    "ambiguity": True,
                    "completeness": True,
                    "duplicate": True,
                },
                "issues": [],
                "recommendation": f"Question meets academic standards for {co_code}, Bloom level '{bloom.value}', and syllabus alignment.",
                "suggested_rewrite": None,
                "duplicate_info": {"kind": "none", "duplicate": False, "question_id": None, "score": None},
                "ai_provider": "local-neural-nlp",
            }
        elif idx == 17:  # photovoltaic cell demo invalid
            report = {
                "valid": False,
                "detected_bloom": "Understand",
                "confidence": 0.91,
                "syllabus_relevant": False,
                "co_aligned": False,
                "checks": {
                    "grammar": True,
                    "syllabus_relevance": False,
                    "co_alignment": False,
                    "bloom_alignment": True,
                    "difficulty": True,
                    "marks_suitability": True,
                    "ambiguity": True,
                    "completeness": True,
                    "duplicate": True,
                },
                "issues": [
                    "Question appears unrelated to unit 'Searching Algorithms' and prescribed syllabus topics.",
                    "Question content does not align with CO2 (Apply uninformed and heuristic search techniques).",
                ],
                "recommendation": "Replace or rewrite the question to directly assess 'BFS' or 'A* Search' from Searching Algorithms.",
                "suggested_rewrite": "Explain the working mechanism of BFS with a clear illustrative example.",
                "duplicate_info": {"kind": "none", "duplicate": False, "question_id": None, "score": None},
                "ai_provider": "local-neural-nlp",
            }
        elif idx == 18:  # Bloom mismatch demo invalid
            report = {
                "valid": False,
                "detected_bloom": "Create",
                "confidence": 0.93,
                "syllabus_relevant": False,
                "co_aligned": True,
                "checks": {
                    "grammar": True,
                    "syllabus_relevance": False,
                    "co_alignment": True,
                    "bloom_alignment": False,
                    "difficulty": True,
                    "marks_suitability": True,
                    "ambiguity": True,
                    "completeness": True,
                    "duplicate": True,
                },
                "issues": [
                    "Declared Bloom level 'Apply' does not match detected cognitive requirement 'Create'.",
                    "Low semantic alignment with unit 'Neural Networks & Knowledge Representation'.",
                ],
                "recommendation": "Either update declared Bloom level to 'Create' or rewrite the question for Neural Networks.",
                "suggested_rewrite": "Demonstrate the step-by-step application of Backpropagation on a suitable problem instance.",
                "duplicate_info": {"kind": "none", "duplicate": False, "question_id": None, "score": None},
                "ai_provider": "local-neural-nlp",
            }

        q = Question(
            course_id=cs501.id,
            unit_id=unit_map[u_num].id,
            co_id=co_map[co_code].id,
            topic=topic,
            question_text=text,
            marks=marks,
            question_type=qtype,
            bloom_level=bloom,
            difficulty=diff,
            keywords=[topic, co_code, bloom.value],
            source="Manual",
            question_group_id=group_id,
            status=status_val,
            validation_report=report,
            embedding=compute_local_embedding(text),
            version=1,
            created_by=faculty.id,
            approved_by=reviewer.id if status_val == QuestionStatus.Approved else None,
        )
        db.add(q)
        await db.flush()
        db.add(
            QuestionVersion(
                question_id=q.id,
                version_number=1,
                question_text=text,
                bloom_level=bloom.value,
                marks=marks,
                change_reason="Original",
                changed_by=faculty.id,
            )
        )

    # 6. Blueprint for CS501 (70 Marks: 5x2 + 6x5 + 3x10)
    bp = PaperBlueprint(
        course_id=cs501.id,
        title="CS501 End Semester Standard Pattern (70 Marks)",
        exam_type="End Semester Examination",
        total_marks=70,
        duration_minutes=180,
        structure={
            "sections": [
                {
                    "name": "Part A",
                    "question_count": 5,
                    "marks_per_question": 2,
                    "optional_questions": 0,
                    "allowed_bloom_levels": ["Remember", "Understand"],
                    "co_distribution": {},
                    "unit_distribution": {},
                    "question_types": ["Short", "MCQ"],
                    "difficulty": None,
                },
                {
                    "name": "Part B",
                    "question_count": 6,
                    "marks_per_question": 5,
                    "optional_questions": 0,
                    "allowed_bloom_levels": ["Understand", "Apply", "Analyze"],
                    "co_distribution": {},
                    "unit_distribution": {},
                    "question_types": ["Descriptive", "Numerical"],
                    "difficulty": None,
                },
                {
                    "name": "Part C",
                    "question_count": 3,
                    "marks_per_question": 10,
                    "optional_questions": 0,
                    "allowed_bloom_levels": ["Analyze", "Evaluate", "Create"],
                    "co_distribution": {},
                    "unit_distribution": {},
                    "question_types": ["Descriptive", "Numerical"],
                    "difficulty": None,
                },
            ]
        },
    )
    db.add(bp)
    await db.flush()

    db.add_all([
        AuditLog(
            entity_type="Course",
            entity_id=cs501.id,
            action="Course_Seeded",
            performed_by=admin.id,
            metadata_json={"course_code": "CS501", "outcomes": 4, "units": 4},
        ),
        AuditLog(
            entity_type="Blueprint",
            entity_id=bp.id,
            action="Blueprint_Created",
            performed_by=admin.id,
            metadata_json={"title": bp.title, "total_marks": 70},
        ),
    ])
    await db.commit()
