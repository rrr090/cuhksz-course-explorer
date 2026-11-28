"""First-pass course profiles, written in-session from the library descriptions,
syllabi and general knowledge of each subject. Every prerequisite here is
*inferred* (SIS was not reachable); "need" groups are enforced by the planner,
"rec" codes are only shown as recommended background.

`cuhksz-courses profiles seed` writes data/profiles/CODE.json for every course
whose profile file is missing or still has "reviewed": false, so profiles you
edit and mark reviewed are never overwritten.

Entry: code -> (summary, topics, need, rec, (math, coding, theory), before, resources, confidence)
  need: "A|B C"  = (A or B) and C      rec: "A B"
"""
from __future__ import annotations

import json
import pathlib

TOPICS = [
    "calculus", "linear-algebra", "probability", "statistics", "optimization", "discrete-math", "numerical-methods",
    "programming", "data-structures", "algorithms", "systems", "architecture", "parallel-computing", "cloud", "databases",
    "software-engineering", "machine-learning", "deep-learning", "generative-models", "reinforcement-learning", "nlp",
    "speech", "computer-vision", "graphics", "multimodal", "robotics", "control", "signals", "embedded", "hardware", "hci",
    "cognition", "neuroscience", "ethics", "policy", "security-privacy", "quantum", "physics", "chemistry", "materials",
    "business", "finance", "accounting", "marketing", "economics", "management", "entrepreneurship", "social-science",
    "research-project", "communication", "language", "agents",
]

R = {  # free preparation resources
    "3b1b-calc": ("3Blue1Brown: Essence of Calculus", "https://www.3blue1brown.com/topics/calculus"),
    "3b1b-la": ("3Blue1Brown: Essence of Linear Algebra", "https://www.3blue1brown.com/topics/linear-algebra"),
    "ocw-1801": ("MIT OCW 18.01SC Single Variable Calculus", "https://ocw.mit.edu/courses/18-01sc-single-variable-calculus-fall-2010/"),
    "ocw-1802": ("MIT OCW 18.02SC Multivariable Calculus", "https://ocw.mit.edu/courses/18-02sc-multivariable-calculus-fall-2010/"),
    "ocw-1806": ("MIT OCW 18.06 Linear Algebra (Strang)", "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/"),
    "ocw-18065": ("MIT OCW 18.065 Matrix Methods in Data Analysis and ML", "https://ocw.mit.edu/courses/18-065-matrix-methods-in-data-analysis-signal-processing-and-machine-learning-spring-2018/"),
    "pauls": ("Paul's Online Math Notes", "https://tutorial.math.lamar.edu/"),
    "stat110": ("Harvard Stat 110 Probability (Blitzstein)", "https://projects.iq.harvard.edu/stat110"),
    "seeing": ("Seeing Theory (visual probability and statistics)", "https://seeing-theory.brown.edu/"),
    "ocw-18650": ("MIT OCW 18.650 Statistics for Applications", "https://ocw.mit.edu/courses/18-650-statistics-for-applications-fall-2016/"),
    "mml": ("Mathematics for Machine Learning (free book)", "https://mml-book.github.io/"),
    "cs50p": ("Harvard CS50P: Introduction to Programming with Python", "https://cs50.harvard.edu/python/"),
    "pytut": ("The official Python tutorial", "https://docs.python.org/3/tutorial/"),
    "missing": ("MIT: The Missing Semester (shell, git, tools)", "https://missing.csail.mit.edu/"),
    "learncpp": ("LearnCpp.com (C++ from scratch)", "https://www.learncpp.com/"),
    "ocw-6006": ("MIT OCW 6.006 Introduction to Algorithms", "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/"),
    "ocw-6042": ("MIT OCW 6.042J Mathematics for Computer Science", "https://ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-fall-2010/"),
    "bookofproof": ("Book of Proof (Hammack, free)", "https://www.people.vcu.edu/~rhammack/BookOfProof/"),
    "islp": ("An Introduction to Statistical Learning (with Python), free", "https://www.statlearning.com/"),
    "cs229": ("Stanford CS229 Machine Learning notes", "https://cs229.stanford.edu/"),
    "d2l": ("Dive into Deep Learning (free, with code)", "https://d2l.ai/"),
    "karpathy": ("Karpathy: Neural Networks Zero to Hero", "https://karpathy.ai/zero-to-hero.html"),
    "pml": ("Murphy: Probabilistic Machine Learning (free drafts)", "https://probml.github.io/pml-book/"),
    "diffusion": ("Hugging Face diffusion models class", "https://github.com/huggingface/diffusion-models-class"),
    "hf-llm": ("Hugging Face LLM course", "https://huggingface.co/learn/llm-course"),
    "hf-agents": ("Hugging Face AI Agents course", "https://huggingface.co/learn/agents-course"),
    "sutton": ("Sutton & Barto: Reinforcement Learning, 2nd ed. (free)", "http://incompleteideas.net/book/the-book-2nd.html"),
    "spinup": ("OpenAI Spinning Up in Deep RL", "https://spinningup.openai.com/"),
    "boyd": ("Boyd & Vandenberghe: Convex Optimization (free book)", "https://web.stanford.edu/~boyd/cvxbook/"),
    "cs231n": ("Stanford CS231n notes (CNNs for vision)", "https://cs231n.github.io/"),
    "szeliski": ("Szeliski: Computer Vision, 2nd ed. (free)", "https://szeliski.org/Book/"),
    "slp3": ("Jurafsky & Martin: Speech and Language Processing, 3rd ed. draft", "https://web.stanford.edu/~jurafsky/slp3/"),
    "cs224n": ("Stanford CS224n (NLP with deep learning)", "https://web.stanford.edu/class/cs224n/"),
    "modernrob": ("Lynch & Park: Modern Robotics (free book + videos)", "https://hades.mech.northwestern.edu/index.php/Modern_Robotics"),
    "manip": ("Tedrake: Robotic Manipulation (MIT, free)", "https://manipulation.mit.edu/"),
    "underact": ("Tedrake: Underactuated Robotics (MIT, free)", "https://underactuated.mit.edu/"),
    "ros2": ("ROS 2 tutorials", "https://docs.ros.org/en/rolling/Tutorials.html"),
    "ocw-6003": ("MIT OCW 6.003 Signals and Systems", "https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/"),
    "ostep": ("Operating Systems: Three Easy Pieces (free)", "https://pages.cs.wisc.edu/~remzi/OSTEP/"),
    "csapp": ("CS:APP (Computer Systems: A Programmer's Perspective) site", "https://csapp.cs.cmu.edu/"),
    "nand2tetris": ("Nand2Tetris (build a computer from gates)", "https://www.nand2tetris.org/"),
    "cs61c": ("Berkeley CS61C Machine Structures", "https://cs61c.org/"),
    "cmu445": ("CMU 15-445 Database Systems", "https://15445.courses.cs.cmu.edu/"),
    "dlsys": ("CMU Deep Learning Systems (dlsyscourse.org)", "https://dlsyscourse.org/"),
    "fsdl": ("Full Stack Deep Learning", "https://fullstackdeeplearning.com/"),
    "efficientml": ("MIT Han Lab: TinyML and Efficient Deep Learning", "https://hanlab.mit.edu/courses/2024-fall-65940"),
    "llnl-par": ("LLNL: Introduction to Parallel Computing", "https://hpc.llnl.gov/documentation/tutorials/introduction-parallel-computing-tutorial"),
    "cuda": ("NVIDIA CUDA C++ Programming Guide", "https://docs.nvidia.com/cuda/cuda-c-programming-guide/"),
    "swe-google": ("Software Engineering at Google (free book)", "https://abseil.io/resources/swe-book"),
    "games101": ("GAMES101: Modern Computer Graphics (Lingqi Yan)", "https://sites.cs.ucsb.edu/~lingqi/teaching/games101.html"),
    "nng": ("Nielsen Norman Group articles on UX", "https://www.nngroup.com/articles/"),
    "quantumcountry": ("Quantum Country (quantum computing primer)", "https://quantum.country/"),
    "ibmq": ("IBM Quantum Learning", "https://learning.quantum.ibm.com/"),
    "feynman": ("The Feynman Lectures on Physics (free online)", "https://www.feynmanlectures.caltech.edu/"),
    "osu-phys1": ("OpenStax University Physics vol. 1", "https://openstax.org/details/books/university-physics-volume-1"),
    "osu-phys2": ("OpenStax University Physics vol. 2", "https://openstax.org/details/books/university-physics-volume-2"),
    "osu-phys3": ("OpenStax University Physics vol. 3", "https://openstax.org/details/books/university-physics-volume-3"),
    "tong-dyn": ("David Tong: Classical Dynamics lecture notes", "https://www.damtp.cam.ac.uk/user/tong/dynamics.html"),
    "tong-em": ("David Tong: Electromagnetism lecture notes", "https://www.damtp.cam.ac.uk/user/tong/em.html"),
    "tong-stat": ("David Tong: Statistical Physics lecture notes", "https://www.damtp.cam.ac.uk/user/tong/statphys.html"),
    "tong-qm": ("David Tong: Quantum Mechanics lecture notes", "https://www.damtp.cam.ac.uk/user/tong/qm.html"),
    "ocw-804": ("MIT OCW 8.04 Quantum Physics I", "https://ocw.mit.edu/courses/8-04-quantum-physics-i-spring-2016/"),
    "os-chem": ("OpenStax Chemistry 2e", "https://openstax.org/details/books/chemistry-2e"),
    "os-orgchem": ("OpenStax Organic Chemistry", "https://openstax.org/details/books/organic-chemistry"),
    "harvey": ("Harvey: Analytical Chemistry 2.1 (LibreTexts)", "https://chem.libretexts.org/Bookshelves/Analytical_Chemistry/Analytical_Chemistry_2.1_(Harvey)"),
    "dmol": ("White: Deep Learning for Molecules and Materials (free)", "https://dmol.pub/"),
    "os-acct": ("OpenStax Principles of Accounting vol. 1 (Financial)", "https://openstax.org/details/books/principles-financial-accounting"),
    "os-mgmt": ("OpenStax Principles of Management", "https://openstax.org/details/books/principles-management"),
    "os-fin": ("OpenStax Principles of Finance", "https://openstax.org/details/books/principles-finance"),
    "startup": ("Y Combinator Startup School", "https://www.startupschool.org/"),
    "fairml": ("Barocas, Hardt & Narayanan: Fairness and Machine Learning (free)", "https://fairmlbook.org/"),
    "euaiact": ("EU AI Act explorer", "https://artificialintelligenceact.eu/"),
    "progdp": ("Programming Differential Privacy (free book)", "https://programming-dp.com/"),
    "probmods": ("Probabilistic Models of Cognition (free)", "https://probmods.org/"),
    "neuromatch": ("Neuromatch Academy: Computational Neuroscience", "https://compneuro.neuromatch.io/"),
    "bitbybit": ("Salganik: Bit by Bit, social research in the digital age (free)", "https://www.bitbybitbook.com/"),
    "mesa": ("Mesa: agent-based modelling in Python", "https://mesa.readthedocs.io/"),
    "elementsai": ("Elements of AI (free intro course)", "https://www.elementsofai.com/"),
    "git": ("Learn Git Branching (interactive)", "https://learngitbranching.js.org/"),
    "open3d": ("Open3D documentation (point clouds, meshes)", "https://www.open3d.org/docs/"),
}

S = "Seen from the scheme title only so far; details are a best guess until a syllabus is available."
EXPLORE = "Seminar-style AI exploration course: talks, small projects and reflections that introduce AI research and applications at SAI."
P = {
    # ---------- Year 1 / School Package ----------
    "AIE1001": ("First programming course of the major, in Python: variables, control flow, functions, data structures, files, basic OOP, and small AI-flavoured programs.", "programming", "", "", (1, 4, 1), ["Install Python and VS Code; write a few small scripts", "Practise loops, lists and dicts until they feel natural"], ["cs50p", "pytut", "missing"], "medium"),
    "AIE1901": (EXPLORE, "research-project communication", "", "", (1, 1, 1), ["Follow a couple of SAI faculty pages to see what research is done here"], ["elementsai"], "low"),
    "AIE1902": (EXPLORE, "research-project communication", "", "", (1, 2, 1), [], ["elementsai"], "low"),
    "MAT1001": ("One-variable calculus with an emphasis on understanding and computation: limits, continuity, derivatives and their applications, optimisation, integrals and the fundamental theorem, techniques of integration.", "calculus", "", "", (4, 0, 3), ["Review functions, trigonometry, exponentials and logarithms", "Practise algebraic manipulation; most lost marks are algebra slips"], ["3b1b-calc", "ocw-1801", "pauls"], "high"),
    "MAT1011": ("Honours version of Calculus I: the same material treated with proofs (epsilon-delta limits, completeness of the reals), for students who want a solid base for advanced mathematics.", "calculus", "", "", (5, 0, 5), ["Get used to reading and writing proofs (induction, contradiction)"], ["bookofproof", "ocw-1801"], "medium"),
    "MAT1002": ("Continuation of Calculus I: sequences and series, then multivariable calculus: partial derivatives, gradients, multiple integrals, and vector calculus basics. Gradients are what ML optimisation is built on.", "calculus", "MAT1001|MAT1011", "", (4, 0, 3), ["Be fluent with single-variable derivatives and integrals", "Review vectors and the dot product"], ["ocw-1802", "3b1b-calc", "pauls"], "medium"),
    "MAT1012": ("Honours Calculus II: multivariable calculus and series with rigorous proofs, continuing MAT1011.", "calculus", "MAT1011|MAT1001", "", (5, 0, 5), ["Comfort with epsilon-delta arguments from MAT1011"], ["ocw-1802", "bookofproof"], "medium"),
    "MAT2040": ("Linear algebra: linear systems, matrices, vector spaces, determinants, linear maps, orthogonality, eigenvalues, quadratic forms and (if time) the SVD. Probably the single most-used maths course in AI.", "linear-algebra", "", "", (4, 1, 3), ["Watch the 3Blue1Brown series for geometric intuition before term starts"], ["3b1b-la", "ocw-1806", "mml"], "medium"),
    "MAT2041": ("Applied linear algebra: the core of MAT2040 with more emphasis on applications and computation (least squares, SVD, data examples).", "linear-algebra numerical-methods", "", "", (4, 2, 2), ["3Blue1Brown linear algebra series"], ["3b1b-la", "ocw-18065"], "low"),
    "MAT2042": ("Honours linear algebra: vector spaces and linear maps with proofs, diagonalisation, Jordan form, matrix exponential, and the spectral theorem.", "linear-algebra", "", "", (5, 0, 5), ["Proof-writing practice", "3Blue1Brown linear algebra for intuition"], ["3b1b-la", "bookofproof", "ocw-1806"], "medium"),
    "AIE2040": ("Probability and statistics for AI: random variables, distributions, expectation, limit theorems, estimation, hypothesis testing and regression, with an eye on machine learning use.", "probability statistics", "MAT1002|MAT1012", "MAT2040", (4, 2, 3), ["Review multivariable integration and summations", "Do the first units of Stat 110"], ["stat110", "seeing", "islp"], "low"),
    "STA2001H": ("Honours probability and statistics I: rigorous probability models, random variables and distributions, expectation, limit theorems; the base for STA2002H.", "probability statistics", "MAT1002|MAT1012", "", (5, 1, 4), ["Counting and combinatorics practice", "Multivariable integration"], ["stat110", "seeing"], "medium"),
    "CHM1001": ("General chemistry for science and engineering: atomic structure, periodicity, bonding, equilibria (acid/base), kinetics, thermochemistry.", "chemistry", "", "", (2, 0, 2), ["High-school chemistry review: moles, stoichiometry"], ["os-chem"], "medium"),
    "MGT2020": ("Introduction to management: planning, organising, leading and controlling, the history of management thought, and current approaches; case-based.", "management business", "", "", (1, 0, 2), [], ["os-mgmt"], "medium"),
    "PHY1001": ("Calculus-based mechanics: kinematics, Newton's laws, work and energy, momentum, rotation, oscillations and gravitation.", "physics", "", "MAT1001", (3, 0, 3), ["Derivatives and basic integrals", "Vectors and free-body diagrams"], ["osu-phys1", "feynman"], "low"),
    # ---------- Major Required ----------
    "AIE1003": ("Ethics of AI, data and algorithms: fairness, bias, transparency, privacy and accountability, with case studies; essay and discussion based.", "ethics", "", "", (1, 0, 2), ["Read a few chapters of Fairness and Machine Learning"], ["fairml"], "low"),
    "AIE1004": ("AI regulation and governance: how AI is regulated (China, EU AI Act, US), standards, risk classification and corporate governance.", "policy ethics", "", "AIE1003", (1, 0, 2), [], ["euaiact"], "low"),
    "AIE1903": (EXPLORE, "research-project communication", "", "", (1, 2, 1), [], [], "low"),
    "AIE1904": (EXPLORE, "research-project communication", "", "", (1, 2, 1), [], [], "low"),
    "AIE2001": ("Introduction to cognitive science: how minds perceive, learn, reason and use language, and how this relates to AI models.", "cognition neuroscience", "", "", (2, 1, 3), [], ["probmods"], "low"),
    "AIE3901": ("AI practicum I: a supervised team project applying ML to a real problem, with milestones, code and reports.", "research-project machine-learning software-engineering", "AIE3007", "CSC3200", (2, 4, 2), ["Be comfortable with git and a Python ML stack"], ["git", "fsdl"], "low"),
    "AIE3902": ("AI practicum II: continuation of the practicum with a larger or follow-up project.", "research-project machine-learning software-engineering", "AIE3901", "", (2, 4, 2), [], ["fsdl"], "low"),
    "AIE3007": ("Core machine learning: supervised learning (linear/logistic regression, SVM, trees, ensembles), unsupervised learning, model selection and an introduction to neural networks, with Python practice.", "machine-learning statistics optimization", "AIE1001 MAT2040|MAT2041|MAT2042 AIE2040|STA2001H", "MAT1002", (4, 4, 3), ["Linear algebra (matrix calculus basics) and probability", "NumPy and pandas"], ["islp", "cs229", "mml"], "low"),
    "AIE4901": ("Capstone project I: a year-long individual or team project with a supervisor, ending in a thesis-style report.", "research-project", "AIE3007", "AIE3902", (2, 4, 3), ["Start talking to possible supervisors in Year 3"], [], "low"),
    "AIE4902": ("Capstone project II: completion, evaluation and presentation of the capstone.", "research-project", "AIE4901", "", (2, 4, 3), [], [], "low"),
    "CSC3200": ("Data structures (lists, stacks, queues, trees, heaps, hash tables, graphs) and advanced programming, probably in C++ (check the syllabus), with complexity analysis.", "data-structures algorithms programming", "AIE1001", "", (2, 5, 3), ["If the course uses C++: learn pointers, references and classes beforehand", "Practise easy LeetCode problems"], ["learncpp", "ocw-6006"], "medium"),
    "ECE3300": ("AI infrastructure: GPUs and accelerators, distributed training, model serving and the software stack (PyTorch, CUDA, clusters).", "systems hardware parallel-computing deep-learning", "AIE3007", "CSC3200", (2, 4, 2), ["Learn the Linux command line", "Train a small PyTorch model on a GPU"], ["dlsys", "fsdl", "missing"], "low"),
    # ---------- no-stream core electives ----------
    "AIE3010": ("Generative AI: autoregressive models and transformers, VAEs, GANs, diffusion models and large language models, with hands-on projects. " + S, "generative-models deep-learning nlp", "AIE3007", "MAT2040", (4, 4, 3), ["Build a tiny GPT following Karpathy"], ["karpathy", "diffusion", "d2l"], "low"),
    "AIE3012": ("Probabilistic inference and decision making: Bayesian networks, graphical models, sampling and variational inference, and decisions under uncertainty (MDPs, utility). " + S, "probability machine-learning reinforcement-learning", "AIE2040|STA2001H", "AIE3007", (4, 3, 4), ["Strong probability (conditional, Bayes' rule)"], ["pml", "probmods"], "low"),
    "AIE3015": ("AI privacy and security: adversarial examples, data poisoning, model stealing, differential privacy and federated learning. " + S, "security-privacy machine-learning ethics", "AIE3007", "", (3, 3, 3), [], ["progdp"], "low"),
    "AIE3100": ("Software development with LLM coding assistants: prompting, code review, testing and building real projects with AI tools. " + S, "software-engineering programming nlp agents", "AIE1001", "CSC3200", (1, 5, 1), ["Use git daily; build a small project end to end"], ["missing", "git", "swe-google"], "low"),
    "AIE3206": ("AI agents and simulations: LLM-based agents, tool use, multi-agent systems and agent-based simulation. " + S, "agents reinforcement-learning nlp", "AIE3007", "", (2, 4, 2), [], ["hf-agents", "mesa"], "low"),
    # ---------- # courses and others ----------
    "AIE2081": ("Independent study under a faculty supervisor (# course: at most 6 units of # courses count toward the major).", "research-project", "", "", (2, 3, 2), ["Find a supervisor and agree on a topic before term"], [], "low"),
    "AIE2082": ("Independent study II (# course).", "research-project", "", "", (2, 3, 2), [], [], "low"),
    "AIE2083": ("Independent study III (# course).", "research-project", "", "", (2, 3, 2), [], [], "low"),
    "AIE3905": ("AI and society in action: a community or industry project applying AI to social problems (# course).", "research-project ethics social-science", "", "", (1, 2, 1), [], [], "low"),
    "AIE4100": ("Industrial practice / internship: credit for a supervised AI internship.", "research-project", "", "", (1, 3, 1), ["Prepare a CV and GitHub portfolio in Year 2-3"], [], "low"),
    # ---------- Theory & Technology stream ----------
    "DDA4230": ("Reinforcement learning: bandits, MDPs, dynamic programming, Monte Carlo and TD learning, actor-critic, off-policy learning and deep RL.", "reinforcement-learning machine-learning probability", "AIE3007", "MAT3007", (4, 4, 4), ["Probability and expectations; Python/NumPy", "Read Sutton & Barto chapters 1-3"], ["sutton", "spinup"], "medium"),
    "DDA4220": ("Deep learning: MLPs, backpropagation, CNNs, RNNs, attention and transformers, training tricks and applications, with PyTorch projects.", "deep-learning machine-learning computer-vision nlp", "AIE3007", "MAT2040", (3, 5, 3), ["Learn PyTorch basics", "Matrix calculus (gradients of vector functions)"], ["d2l", "karpathy", "cs231n"], "medium"),
    "MAT3007": ("Optimisation: linear programming and duality, simplex, unconstrained and constrained nonlinear optimisation, KKT conditions, gradient methods.", "optimization linear-algebra", "MAT2040|MAT2041|MAT2042 MAT1002|MAT1012", "", (5, 2, 4), ["Solid linear algebra and multivariable calculus"], ["boyd"], "medium"),
    "STA2002H": ("Honours probability and statistics II: estimation theory, sufficiency, likelihood, hypothesis testing, confidence intervals and linear models. Officially it follows STA2001H; the AI theory pattern also allows AIE2040 before it.", "statistics probability", "STA2001H|AIE2040", "", (5, 1, 5), ["Review STA2001H / AIE2040 distributions and limit theorems"], ["ocw-18650", "stat110"], "low"),
    "AIE3002": ("AI and quantum computing: qubits, circuits, quantum algorithms and quantum machine learning. " + S, "quantum linear-algebra machine-learning", "MAT2040|MAT2041|MAT2042", "AIE3007", (4, 3, 4), ["Complex numbers and linear algebra"], ["quantumcountry", "ibmq"], "low"),
    "AIE3003": ("Computational neurotechnology: neural signals (EEG/spikes), brain-computer interfaces and ML for neural data. " + S, "neuroscience signals machine-learning", "", "AIE3007 AIE2001", (3, 3, 3), [], ["neuromatch"], "low"),
    "AIE3004": ("Computational social science: using data, networks, text analysis and simulation to study social behaviour. " + S, "social-science statistics machine-learning", "AIE2040|STA2001H", "AIE3007", (2, 3, 2), [], ["bitbybit", "mesa"], "low"),
    "AIE3005": ("Signal analysis and representation: Fourier and wavelet transforms, sampling, filtering, and sparse and learned representations of signals. Required for the Embodied stream.", "signals linear-algebra", "MAT1002|MAT1012 MAT2040|MAT2041|MAT2042", "", (4, 2, 3), ["Complex numbers, series and integrals"], ["ocw-6003"], "low"),
    "AIE3006": ("Introduction to embodied AI: robots and agents that perceive and act in the physical world, simulation and learning-based control. " + S, "robotics reinforcement-learning computer-vision", "", "AIE3007", (3, 3, 2), [], ["manip"], "low"),
    "CSC3001": ("Discrete mathematics with an emphasis on proofs: logic, proof techniques, recursion, number theory, graph theory and counting.", "discrete-math", "", "", (4, 0, 5), ["Practise proofs by induction"], ["bookofproof", "ocw-6042"], "medium"),
    "CSC3050": ("Computer architecture: instruction set architecture, datapath and control, pipelining, memory hierarchy, I/O and multiprocessors.", "architecture hardware systems", "", "CSC3200", (2, 3, 3), ["Learn some C and binary/hex arithmetic"], ["nand2tetris", "cs61c"], "medium"),
    "CSC3060": ("Introduction to computer systems: data representation, machine-level code, memory, linking, processes and system-level I/O (CS:APP style).", "systems architecture programming", "", "CSC3200", (2, 4, 3), ["Learn C and pointers"], ["csapp", "missing"], "low"),
    "CSC3150": ("Operating systems: processes and threads, scheduling, synchronisation, memory management, file systems and design trade-offs.", "systems programming", "CSC3200", "CSC3060", (2, 4, 3), ["C programming and pointers"], ["ostep"], "medium"),
    "CSC3160": ("Speech and language processing: phonetics, morphology, syntax and semantics, and how linguistic knowledge is used in speech and language systems.", "speech nlp language", "", "AIE3007", (2, 3, 3), [], ["slp3"], "medium"),
    "CSC3170": ("Database systems: relational model, SQL, ER modelling, normalisation, indexing, transactions, data warehousing and analytics.", "databases systems", "", "CSC3200", (2, 3, 2), ["Try some SQL (SQLite) on a small dataset"], ["cmu445"], "medium"),
    "CSC3185": ("Multimedia systems: representation and compression of images, audio and video (JPEG, MPEG) and multimedia communication.", "signals systems", "", "", (3, 3, 2), [], [], "medium"),
    "CSC4001": ("Software engineering: requirements, design, testing, version control, agile processes and a team software project.", "software-engineering programming", "CSC3200", "", (1, 4, 2), ["Use git and write tests in a personal project"], ["swe-google", "git"], "low"),
    "CSC4005": ("Parallel programming: parallel architectures, MPI/OpenMP/CUDA-style programming, synchronisation, and parallel computing for HPC and ML.", "parallel-computing systems", "CSC3200", "", (2, 5, 3), ["C/C++ and Linux"], ["llnl-par", "cuda"], "medium"),
    "CSC4012": ("Quantum computation and information: qubits, gates and circuits, entanglement, quantum algorithms (Deutsch-Jozsa, Grover, Shor) and error correction.", "quantum linear-algebra", "MAT2040|MAT2041|MAT2042", "AIE2040 STA2001H", (5, 1, 5), ["Complex linear algebra (unitary matrices, tensor products)"], ["quantumcountry", "ibmq"], "medium"),
    "CSC4100": ("Natural language processing: language models, word embeddings, sequence models, transformers and pretraining, and NLP tasks.", "nlp deep-learning machine-learning", "AIE3007", "DDA4220", (3, 4, 3), ["PyTorch and basic deep learning"], ["cs224n", "slp3", "hf-llm"], "medium"),
    "CSC4107": ("High-performance computing: performance analysis, parallel algorithms and running large computations on clusters and accelerators.", "parallel-computing systems numerical-methods", "CSC3200", "CSC4005", (3, 4, 3), [], ["llnl-par", "cuda"], "low"),
    "CSC4120": ("Design and analysis of algorithms: correctness and complexity, recurrences, divide and conquer, dynamic programming, graph algorithms and NP-completeness.", "algorithms discrete-math", "CSC3200", "CSC3001", (4, 2, 5), ["Data structures and proof by induction"], ["ocw-6006"], "medium"),
    "CSC4130": ("Introduction to human-computer interaction: principles and theories of HCI, user research, prototyping and evaluation. No prior HCI or psychology needed.", "hci cognition", "", "", (1, 2, 2), [], ["nng"], "medium"),
    "CSC4140": ("Computer graphics: transformations, rasterisation, shading, texture mapping, geometry and meshes, ray tracing and animation.", "graphics linear-algebra", "CSC3200 MAT2040|MAT2041|MAT2042", "", (4, 4, 3), ["Linear algebra (transformations) and C++"], ["games101"], "medium"),
    "CSC4160": ("Cloud computing: cloud architecture, virtualisation, cloud services, big-data analytics and programming toolkits.", "cloud systems", "", "CSC3200 CSC3150", (1, 4, 2), ["Linux, Docker basics"], ["missing"], "medium"),
    "CSC4220": ("Matrix computation: hands-on numerical linear algebra (LU, QR, SVD, eigenvalue and iterative methods) for ML, optimisation and statistics.", "numerical-methods linear-algebra", "MAT2040|MAT2041|MAT2042", "", (4, 3, 3), ["NumPy; review linear algebra"], ["ocw-18065"], "medium"),
    "CSC4240": ("Data Spaces. " + S, "databases", "", "CSC3170", (2, 3, 2), [], [], "low"),
    "DDA3005": ("Numerical methods: linear systems and factorisations, conditioning and errors, least squares, eigenvalues, interpolation, root finding and ODE solvers.", "numerical-methods linear-algebra", "MAT2040|MAT2041|MAT2042 MAT1002|MAT1012", "", (4, 3, 3), ["Python/NumPy, linear algebra"], ["ocw-18065"], "medium"),
    "DDA4210": ("Advanced machine learning: ensemble methods, learning theory, recommender systems, nonlinear dimension reduction, spectral clustering and generative models (VAE, GAN).", "machine-learning generative-models statistics", "AIE3007", "", (4, 4, 4), ["Solid ML basics"], ["pml", "cs229"], "medium"),
    "DDA4250": ("Mathematical theory of deep learning: neural network calculus, approximation results, and optimisation and generalisation theory.", "deep-learning optimization", "AIE3007 MAT2040|MAT2041|MAT2042", "MAT3007", (5, 1, 5), ["Real analysis style reasoning, probability"], ["mml", "d2l"], "medium"),
    "ECE3060": ("Introduction to robotics: robot types, coordinate frames and homogeneous transforms, forward/inverse kinematics, Jacobians, dynamics and control basics. Required for Embodied.", "robotics linear-algebra control", "MAT2040|MAT2041|MAT2042", "PHY1001", (4, 3, 3), ["Rotation matrices and vectors"], ["modernrob"], "medium"),
    "ECE3080": ("Embedded systems on ARM Cortex microcontrollers: architecture, registers, memory and I/O, buses, interrupts and peripherals. The library guide is titled 'Microprocessor and Computer Systems', so content may have changed.", "embedded hardware programming", "", "AIE1001", (2, 4, 2), ["C programming"], [], "low"),
    "ECE4011": ("Robotics and intelligent systems: perception, planning and learning for autonomous robots. " + S, "robotics control machine-learning", "", "ECE3060", (3, 3, 3), [], ["modernrob", "underact"], "low"),
    "ECE4513": ("Image processing and computer vision: filtering, transforms, features, segmentation, geometry and deep-learning methods for vision.", "computer-vision signals deep-learning", "MAT2040|MAT2041|MAT2042", "AIE3007", (4, 4, 3), ["NumPy/OpenCV basics"], ["szeliski", "cs231n"], "medium"),
    "STA4001": ("Stochastic processes: Markov chains, Poisson processes, renewal theory, continuous-time Markov chains and Brownian motion.", "probability", "STA2001H|AIE2040", "", (5, 1, 5), ["Strong probability"], ["stat110"], "low"),
    # ---------- Embodied stream ----------
    "AIE3201": ("Embodied perception: vision, depth and multi-sensor perception for robots and agents (detection, tracking, SLAM basics). " + S, "computer-vision robotics deep-learning", "AIE3007", "AIE3005", (3, 4, 3), [], ["szeliski", "cs231n"], "low"),
    "AIE3202": ("Embodied planning and control: motion planning, feedback control, optimal control and learning-based control for robots. " + S, "control robotics reinforcement-learning optimization", "ECE3060", "AIE3201", (4, 4, 3), [], ["underact", "modernrob"], "low"),
    "AIE3001": ("AI and human-computer interaction: designing interactive AI systems, user studies and human-AI collaboration. " + S, "hci cognition", "", "", (1, 3, 2), [], ["nng"], "low"),
    "AIE3203": ("Multimodal learning: models that combine vision, language and audio (CLIP-style contrastive learning, vision-language models). " + S, "multimodal deep-learning computer-vision nlp", "AIE3007", "DDA4220", (3, 4, 3), [], ["d2l", "hf-llm"], "low"),
    "ECE4310": ("Programming for robotics: ROS, robot software architecture, simulation and real robot programming.", "robotics programming software-engineering", "", "ECE3060", (2, 5, 2), ["Linux and Python/C++"], ["ros2"], "low"),
    "ECE4320": ("Hardware acceleration for efficient AI: model compression, quantisation, accelerators (GPU/FPGA/ASIC) and hardware-software co-design. " + S, "hardware deep-learning architecture", "AIE3007", "CSC3050", (3, 4, 3), [], ["efficientml"], "low"),
    "ECE4520": ("3D data processing: point clouds, meshes, 3D reconstruction and registration, and deep learning on 3D data.", "computer-vision graphics deep-learning", "MAT2040|MAT2041|MAT2042", "AIE3007", (4, 4, 3), [], ["open3d", "szeliski"], "low"),
    # ---------- AI for Science stream ----------
    "CHM2310": ("Organic chemistry I: bonding and structure, stereochemistry, reaction mechanisms and the main classes of organic reactions.", "chemistry", "", "CHM1001", (1, 0, 3), ["Review CHM1001 bonding"], ["os-orgchem"], "medium"),
    "MSE2001": ("Chemical foundation for materials: organic chemistry concepts (bonding, structure, reactivity) tailored for materials science.", "chemistry materials", "", "CHM1001", (1, 0, 3), [], ["os-orgchem"], "medium"),
    "MSE2002": ("Physics foundation for materials: atomic, molecular and crystal structure, thermodynamics and phase transitions.", "physics materials", "", "PHY1001", (3, 0, 3), [], ["osu-phys2"], "medium"),
    "PHY1010": ("Thermodynamics and electromagnetism: heat, the laws of thermodynamics, entropy, kinetic theory, then electrostatics, circuits, magnetism and Maxwell's equations.", "physics", "PHY1001", "MAT1002", (4, 0, 3), ["Mechanics (PHY1001) and multivariable calculus"], ["osu-phys2", "feynman"], "medium"),
    "PHY2020": ("Optics, special relativity and quantum physics with an introduction to particle physics.", "physics quantum", "MAT1002|MAT1012", "PHY1001 PHY1010", (4, 0, 4), [], ["osu-phys3", "feynman"], "medium"),
    "CHM2210": ("Scheme title: Analytical Chemistry. The library guide for this code describes Inorganic Chemistry (main-group and transition-metal chemistry), so check the current syllabus.", "chemistry", "", "CHM1001", (2, 0, 3), [], ["harvey", "os-chem"], "low"),
    "CHM4342": ("AI for chemistry: machine learning on molecules and materials: representations, property prediction, generative design. " + S, "chemistry machine-learning deep-learning", "AIE3007", "CHM1001", (3, 4, 3), [], ["dmol"], "low"),
    "PHY3002": ("Electrodynamics for non-physics majors: generation, propagation and manipulation of electromagnetic radiation, the basis for wireless and electronics.", "physics", "PHY1010", "MAT1002", (5, 0, 4), ["Vector calculus (div, curl, Gauss/Stokes)"], ["tong-em"], "medium"),
    "PHY3110": ("Classical mechanics: Newtonian review, Lagrangian and Hamiltonian mechanics, central forces, rigid bodies, oscillations and canonical transformations.", "physics", "PHY1001", "MAT1002", (5, 0, 4), ["Differential equations, multivariable calculus"], ["tong-dyn"], "medium"),
    "PHY3260": ("Statistical physics foundations for AI: entropy, free energy, Boltzmann distribution, variational and mean-field methods, and their role in deep generative models.", "physics probability generative-models", "", "AIE3007 AIE2040", (5, 2, 5), [], ["tong-stat", "d2l"], "medium"),
    "PHY3410": ("Quantum mechanics I: wavefunctions and the Schrödinger equation, 1D problems, the harmonic oscillator, 3D problems, spin and angular momentum.", "physics quantum linear-algebra", "MAT2040|MAT2041|MAT2042", "PHY2020", (5, 0, 5), ["Linear algebra and differential equations"], ["tong-qm", "ocw-804"], "medium"),
    # ---------- AI for Business stream ----------
    "ACT2111": ("Introductory financial accounting: recording transactions, the accounting cycle and preparing and reading financial statements.", "accounting business", "", "", (1, 0, 2), [], ["os-acct"], "medium"),
    "BMA3001": ("Data analytics for business: data cleaning, visualisation, regression and classification applied to business decisions. " + S, "statistics machine-learning business", "", "AIE2040", (2, 3, 2), ["pandas basics"], ["islp"], "low"),
    "ECO3080": ("Machine learning for business and economics: Python data handling, supervised and unsupervised learning, learning theory and applications to economic problems.", "machine-learning economics statistics", "", "AIE2040 MAT2040", (3, 3, 3), [], ["islp"], "medium"),
    "FIN2010": ("Financial management: time value of money, valuation of bonds and stocks, risk and return, and corporate financial decisions.", "finance business", "", "ACT2111", (2, 0, 2), [], ["os-fin"], "medium"),
    "MKT3310": ("Marketing analytics: exploring and visualising customer and market data and turning it into marketing insight.", "marketing statistics business", "", "AIE2040", (2, 2, 2), [], ["islp"], "medium"),
    "ACT4244": ("AI for accounting practice: automation, anomaly/fraud detection and analytics in accounting and auditing.", "accounting machine-learning business", "ACT2111", "", (2, 3, 2), [], ["os-acct"], "low"),
    "BMA3011": ("Introduction to system analysis and design: requirements, modelling (UML), and designing information systems for organisations. " + S, "software-engineering business", "", "", (1, 2, 2), [], [], "low"),
    "ECO3090": ("Machine learning for financial economics: forecasting, asset pricing and risk with ML methods.", "machine-learning finance economics", "", "ECO3080 FIN2010", (3, 3, 3), [], ["islp"], "low"),
    "FIN3090": ("AI applications in finance: trading, credit, risk management and fintech with ML.", "finance machine-learning", "FIN2010", "AIE3007", (3, 3, 2), [], ["os-fin", "islp"], "low"),
    "MGT4230": ("Innovation and entrepreneurship: idea generation, market validation, business models, funding and pitching, with a startup project.", "entrepreneurship management business", "", "", (1, 1, 2), [], ["startup"], "medium"),
    "MKT4180": ("AI in marketing: fundamentals of AI in business, interpretable models (linear and nonlinear) and practical marketing applications.", "marketing machine-learning business", "", "MKT3310", (2, 3, 2), [], ["islp"], "medium"),
}

# Assessment weights come only from public SIS outlines (shown on the course page), never from Blackboard syllabi.
ASSESSMENT: dict[str, list] = {}
TEXTBOOKS = {"MAT1001": ["Thomas' Calculus, 14th ed. in SI Units (Thomas, Weir, Hass)"]}
SOURCES: dict[str, list] = {}


def profile(code: str) -> dict:
    summary, topics, need, rec, (m, c, t), before, res, conf = P[code]
    groups = [g.split("|") for g in need.split()]
    prereqs = [{"code": a, "kind": "inferred", "note": "one of " + " / ".join(g) if len(g) > 1 else ""} for g in groups for a in g]
    prereqs += [{"code": a, "kind": "recommended", "note": "helpful background, not enforced"} for a in rec.split()]
    tags = topics.split()
    bad = [x for x in tags if x not in TOPICS]
    if bad:
        raise ValueError(f"{code}: unknown topics {bad}")
    return {
        "code": code,
        "summary": summary,
        "topics": tags,
        "prereqs": prereqs,
        "prereq_groups": groups,
        "intensity": {"math": m, "coding": c, "theory": t},
        "assessment": ASSESSMENT.get(code, []),
        "textbooks": TEXTBOOKS.get(code, []),
        "prep": {"before": before, "resources": [{"title": R[k][0], "url": R[k][1]} for k in res]},
        "sources": SOURCES.get(code, []) + ["library course guide", "scheme title", "general subject knowledge"],
        "confidence": conf,
        "reviewed": False,
    }


def seed(root: pathlib.Path) -> tuple[int, int]:
    out = root / "data" / "profiles"
    out.mkdir(parents=True, exist_ok=True)
    written = kept = 0
    for code in P:
        path = out / f"{code}.json"
        if path.exists() and json.loads(path.read_text(encoding="utf-8")).get("reviewed"):
            kept += 1
            continue
        path.write_text(json.dumps(profile(code), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written += 1
    return written, kept
