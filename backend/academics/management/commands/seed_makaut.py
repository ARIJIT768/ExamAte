from django.core.management.base import BaseCommand
from django.db import transaction

from academics.models import (
    AcademicYear,
    College,
    Course,
    ExamPattern,
    LearningOutcome,
    Regulation,
    Semester,
    Subject,
    Syllabus,
    Unit,
    University,
)


DETAILED_UNITS = {
    "PCC-CS301": [
        (1, "Asymptotic Analysis & Linear Structures", ["Time/space complexity", "Arrays", "Stacks", "Queues", "Linked Lists"], 10, 20),
        (2, "Trees & Balanced Search Trees", ["Binary Trees", "BST", "AVL Trees & LL/RR/LR/RL rotations", "B-Trees"], 10, 25),
        (3, "Graphs & Shortest Paths", ["BFS", "DFS", "Prim's & Kruskal's MST", "Dijkstra's algorithm"], 10, 25),
        (4, "Sorting, Searching & Hashing", ["QuickSort", "MergeSort", "HeapSort", "Hash functions & collision resolution"], 8, 30),
    ],
    "PCC-CS302": [
        (1, "Basic Structure of Computers", ["Von Neumann architecture", "Bus structures", "Instruction cycle", "Addressing modes"], 8, 20),
        (2, "ALU & Arithmetic Operations", ["Booth's multiplication", "Restoring/non-restoring division", "IEEE-754 floating point"], 10, 25),
        (3, "Memory Hierarchy & Cache", ["RAM/ROM", "Cache mapping (Direct, Associative, Set-Associative)", "Virtual memory"], 10, 30),
        (4, "Pipelining & I/O Organization", ["Instruction pipelining", "Pipeline hazards", "DMA", "Interrupt-driven I/O"], 10, 25),
    ],
    "PCC-CS502": [
        (1, "Processes & CPU Scheduling", ["Process states", "PCB", "FCFS, SJF, Round Robin, Priority scheduling", "Threads"], 10, 25),
        (2, "Synchronization & Deadlocks", ["Critical section", "Semaphores", "Banker's algorithm", "Deadlock handling"], 10, 25),
        (3, "Memory Management", ["Paging", "Segmentation", "Page replacement (FIFO, LRU, Optimal)", "Thrashing"], 10, 25),
        (4, "File Systems & Disk Scheduling", ["Directory structures", "Allocation methods", "FCFS/SSTF/SCAN/C-SCAN"], 8, 25),
    ],
    "PCC-CS601": [
        (1, "ER Model & Relational Algebra", ["ER diagrams", "Keys", "Relational algebra operations", "Tuple calculus"], 8, 20),
        (2, "SQL & Normalization", ["Joins & subqueries", "Functional dependencies", "1NF, 2NF, 3NF, BCNF"], 12, 30),
        (3, "Transactions & Concurrency Control", ["ACID properties", "Serializability", "Two-Phase Locking (2PL)", "Timestamp ordering"], 10, 30),
        (4, "Indexing & Recovery", ["B+ Trees", "Hashing", "Log-based recovery", "Checkpointing"], 8, 20),
    ],
    "PCC-CS602": [
        (1, "OSI & TCP/IP Reference Models", ["Layered architecture", "Physical media", "Multiplexing", "Switching"], 8, 20),
        (2, "Data Link Layer & MAC", ["Framing", "CRC", "Sliding window", "CSMA/CD", "ARP"], 10, 25),
        (3, "Network Layer & Routing", ["IPv4/IPv6 addressing", "Subnetting", "OSPF", "BGP", "Bellman-Ford"], 10, 30),
        (4, "Transport & Application Layers", ["TCP congestion control", "UDP", "HTTP", "DNS", "SMTP"], 10, 25),
    ],
}


class Command(BaseCommand):
    help = "Seed MAKAUT academic structure (university, regulations, colleges, courses, semesters, subjects, units, and validated exam blueprints)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Skip seeding when MAKAUT academic data and validated blueprints already exist.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get("if_empty") and (
            University.objects.filter(code="MAKAUT").exists()
            and ExamPattern.objects.filter(university__code="MAKAUT", is_validated_blueprint=True).exists()
            and Subject.objects.exists()
        ):
            self.stdout.write("MAKAUT academic data already present (skipping seed).")
            return

        makaut, _ = University.objects.get_or_create(
            code="MAKAUT",
            defaults={
                "name": "Maulana Abul Kalam Azad University of Technology, West Bengal",
                "short_name": "MAKAUT",
                "location": "Haringhata, Nadia, West Bengal",
                "website": "https://makautwb.ac.in",
                "is_active": True,
            },
        )

        reg_r2018, _ = Regulation.objects.get_or_create(
            university=makaut,
            code="R2018",
            defaults={
                "name": "MAKAUT Autonomy Curriculum R2018 (AICTE Model)",
                "effective_from_year": 2018,
                "description": "AICTE-aligned B.Tech curriculum effective from 2018 admission batch.",
                "is_active": True,
            },
        )
        reg_r2023, _ = Regulation.objects.get_or_create(
            university=makaut,
            code="R2023",
            defaults={
                "name": "MAKAUT NEP-Aligned Curriculum R2023",
                "effective_from_year": 2023,
                "description": "Updated MAKAUT B.Tech curriculum with enhanced project/skill credits.",
                "is_active": True,
            },
        )

        academic_year, _ = AcademicYear.objects.get_or_create(
            label="2025-2026",
            defaults={"start_year": 2025, "end_year": 2026, "is_current": True},
        )

        colleges = [
            ("Institute of Engineering & Management (IEM)", "IEM", "Kolkata"),
            ("Heritage Institute of Technology", "HITK", "Kolkata"),
            ("Techno Main Salt Lake", "TMSL", "Kolkata"),
            ("Kalyani Government Engineering College", "KGEC", "Kalyani"),
            ("Jalpaiguri Government Engineering College", "JGEC", "Jalpaiguri"),
            ("Haldia Institute of Technology", "HIT", "Haldia"),
        ]
        for name, code, city in colleges:
            College.objects.get_or_create(
                university=makaut,
                name=name,
                defaults={"code": code, "city": city, "is_active": True},
            )

        courses_spec = [
            ("B.Tech", "BTECH-CSE", "CSE", 4, 8),
            ("B.Tech", "BTECH-IT", "IT", 4, 8),
            ("B.Tech", "BTECH-ECE", "ECE", 4, 8),
            ("BCA", "BCA", "Computer Applications", 3, 6),
        ]

        created_courses = {}
        for name, code, branch, years, total_sems in courses_spec:
            course, _ = Course.objects.get_or_create(
                university=makaut,
                code=code,
                branch=branch,
                defaults={
                    "name": name,
                    "regulation": reg_r2018,
                    "duration_years": years,
                    "total_semesters": total_sems,
                    "is_active": True,
                },
            )
            if not course.regulation_id:
                course.regulation = reg_r2018
                course.save(update_fields=["regulation"])
            created_courses[code] = course
            for sem_num in range(1, total_sems + 1):
                Semester.objects.get_or_create(
                    course=course,
                    number=sem_num,
                    defaults={
                        "name": f"Semester {sem_num}",
                        "academic_year": academic_year,
                    },
                )

        cse = created_courses["BTECH-CSE"]
        cse_subjects = {
            1: [
                ("BS-PH101", "Physics-I", 4.0, "Mechanics, optics, wave optics, and quantum basics."),
                ("BS-M101", "Mathematics-IA", 4.0, "Calculus, matrices, and vector spaces."),
                ("ES-EE101", "Basic Electrical Engineering", 4.0, "DC/AC circuits, transformers, and machines."),
            ],
            2: [
                ("BS-CH201", "Chemistry-I", 4.0, "Atomic structure, thermodynamics, electrochemistry."),
                ("BS-M201", "Mathematics-IIA", 4.0, "Probability, statistics, and differential equations."),
                ("ES-CS201", "Programming for Problem Solving", 3.0, "C programming, arrays, pointers, recursion."),
            ],
            3: [
                (
                    "PCC-CS301",
                    "Data Structures and Algorithms",
                    3.0,
                    "Arrays, stacks, queues, linked lists, trees, AVL trees, graphs, sorting, hashing.",
                ),
                (
                    "PCC-CS302",
                    "Computer Organisation",
                    3.0,
                    "CPU architecture, memory hierarchy, ALU, pipelining, I/O organization.",
                ),
                (
                    "ESC-301",
                    "Analog and Digital Electronics",
                    3.0,
                    "Boolean algebra, logic gates, combinational and sequential circuits, op-amps.",
                ),
                ("BSC-301", "Mathematics-III (Differential Calculus)", 2.0, "Partial derivatives and Laplace transforms."),
            ],
            4: [
                ("PCC-CS401", "Discrete Mathematics", 4.0, "Sets, relations, graphs, algebraic structures, logic."),
                ("PCC-CS402", "Computer Architecture", 3.0, "Instruction-level parallelism, cache coherence, RISC/CISC."),
                ("PCC-CS403", "Formal Language & Automata Theory", 3.0, "DFA, NFA, CFG, PDA, Turing machines."),
                ("PCC-CS404", "Design and Analysis of Algorithms", 3.0, "Divide & conquer, greedy, DP, backtracking, NP-completeness."),
            ],
            5: [
                ("PCC-CS501", "Compiler Design", 3.0, "Lexical analysis, parsing, syntax-directed translation, code optimization."),
                ("PCC-CS502", "Operating Systems", 3.0, "Process scheduling, deadlocks, memory management, file systems."),
                ("PCC-CS503", "Object Oriented Programming", 3.0, "Java/OOP principles, inheritance, polymorphism, exception handling."),
                ("ESC-501", "Software Engineering", 3.0, "SDLC, Agile, SRS, testing strategies, UML."),
            ],
            6: [
                ("PCC-CS601", "Database Management Systems", 3.0, "ER model, relational algebra, SQL, normalization, transactions."),
                ("PCC-CS602", "Computer Networks", 3.0, "OSI/TCP-IP, routing, congestion control, application layer protocols."),
            ],
            7: [
                ("PEC-CS701", "Machine Learning", 3.0, "Supervised/unsupervised learning, regression, SVM, neural networks."),
                ("PEC-CS702", "Cloud Computing", 3.0, "Virtualization, IaaS/PaaS/SaaS, containers, security."),
            ],
            8: [
                ("OEC-CS801", "Cryptography and Network Security", 3.0, "Symmetric/asymmetric encryption, RSA, hashing, TLS."),
            ],
        }

        for sem_num, subj_list in cse_subjects.items():
            semester = Semester.objects.get(course=cse, number=sem_num)
            for code, name, credits, desc in subj_list:
                subj, _ = Subject.objects.get_or_create(
                    semester=semester,
                    code=code,
                    defaults={
                        "name": name,
                        "credits": credits,
                        "description": desc,
                        "regulation": reg_r2018,
                    },
                )
                if not subj.regulation_id:
                    subj.regulation = reg_r2018
                    subj.save(update_fields=["regulation"])

                unit_defs = DETAILED_UNITS.get(
                    code,
                    [
                        (1, f"Core Foundations of {name}", [t.strip() for t in desc.split(",") if t.strip()], 10, 50),
                        (2, f"Applied Concepts & University Problems", [f"{name} applications", "MAKAUT exam patterns"], 10, 50),
                    ],
                )

                modules_json = []
                for u_num, u_title, u_topics, hours, weight in unit_defs:
                    unit_obj, _ = Unit.objects.get_or_create(
                        subject=subj,
                        unit_number=u_num,
                        defaults={
                            "title": u_title,
                            "description": ", ".join(u_topics),
                            "topics": u_topics,
                            "contact_hours": hours,
                            "weightage_percent": weight,
                        },
                    )
                    LearningOutcome.objects.get_or_create(
                        unit=unit_obj,
                        code=f"CO{u_num}",
                        defaults={
                            "description": f"Understand and apply {u_title.lower()} in {name}.",
                            "bloom_level": LearningOutcome.BloomLevel.APPLY,
                        },
                    )
                    modules_json.append(
                        {"module": u_num, "title": u_title, "topics": ", ".join(u_topics)}
                    )

                Syllabus.objects.get_or_create(
                    subject=subj,
                    defaults={
                        "title": f"{code} {name} — MAKAUT Syllabus",
                        "modules_summary": desc,
                        "modules": modules_json,
                    },
                )

        # Also add core Semester 3 subjects for IT so IT students have immediate subjects too
        it_course = created_courses["BTECH-IT"]
        it_sem3 = Semester.objects.get(course=it_course, number=3)
        for code, name, credits, desc in cse_subjects[3]:
            it_code = code.replace("CS", "IT") if "CS" in code else code
            it_subj, _ = Subject.objects.get_or_create(
                semester=it_sem3,
                code=it_code,
                defaults={
                    "name": name,
                    "credits": credits,
                    "description": desc,
                    "regulation": reg_r2023,
                },
            )
            Unit.objects.get_or_create(
                subject=it_subj,
                unit_number=1,
                defaults={
                    "title": f"Core {name}",
                    "description": desc,
                    "topics": [t.strip() for t in desc.split(",") if t.strip()],
                    "contact_hours": 12,
                    "weightage_percent": 100,
                },
            )

        blueprint_70 = {
            "blueprint_id": "makaut_btech_70_v1",
            "duration_minutes": 180,
            "maximum_marks": 70,
            "sections": [
                {
                    "name": "Group A (Multiple Choice / Very Short)",
                    "instructions": "Answer all 10 questions",
                    "question_count": 10,
                    "required_attempts": 10,
                    "marks_each": 1,
                    "question_type": "mcq_or_1mark",
                },
                {
                    "name": "Group B (Short Answer)",
                    "instructions": "Answer any three questions",
                    "question_count": 5,
                    "required_attempts": 3,
                    "marks_each": 5,
                    "question_type": "short_answer",
                },
                {
                    "name": "Group C (Long Answer)",
                    "instructions": "Answer any three questions",
                    "question_count": 5,
                    "required_attempts": 3,
                    "marks_each": 15,
                    "question_type": "long_answer",
                },
            ],
        }

        end_sem_pattern, _ = ExamPattern.objects.get_or_create(
            university=makaut,
            course=cse,
            name="MAKAUT B.Tech End-Semester Theory Pattern",
            defaults={
                "regulation": reg_r2018,
                "blueprint_id": "makaut_btech_70_v1",
                "total_marks": 100,
                "external_marks": 70,
                "internal_marks": 30,
                "duration_minutes": 180,
                "description": (
                    "Standard MAKAUT 70-mark end-semester theory exam (3 hours) plus 30 marks continuous evaluation."
                ),
                "structure": blueprint_70,
                "is_validated_blueprint": True,
            },
        )
        if not end_sem_pattern.is_validated_blueprint:
            end_sem_pattern.regulation = reg_r2018
            end_sem_pattern.blueprint_id = "makaut_btech_70_v1"
            end_sem_pattern.structure = blueprint_70
            end_sem_pattern.is_validated_blueprint = True
            end_sem_pattern.save()

        blueprint_30 = {
            "blueprint_id": "makaut_ca_30_v1",
            "duration_minutes": 60,
            "maximum_marks": 30,
            "sections": [
                {
                    "name": "Part A (Short Concepts)",
                    "instructions": "Answer all 5 questions",
                    "question_count": 5,
                    "required_attempts": 5,
                    "marks_each": 2,
                    "question_type": "short_answer",
                },
                {
                    "name": "Part B (Analytical)",
                    "instructions": "Answer any two questions",
                    "question_count": 3,
                    "required_attempts": 2,
                    "marks_each": 10,
                    "question_type": "long_answer",
                },
            ],
        }
        ExamPattern.objects.get_or_create(
            university=makaut,
            course=cse,
            name="MAKAUT Mid-Semester / CA Practice Pattern (30 Marks)",
            defaults={
                "regulation": reg_r2023,
                "blueprint_id": "makaut_ca_30_v1",
                "total_marks": 30,
                "external_marks": 30,
                "internal_marks": 0,
                "duration_minutes": 60,
                "description": "Focused 1-hour internal/continuous assessment practice blueprint.",
                "structure": blueprint_30,
                "is_validated_blueprint": True,
            },
        )

        self.stdout.write(self.style.SUCCESS("Successfully seeded MAKAUT v2 academic data."))
