"""Manually curated career and skill data. Edit this file to add domains or roles."""
# name | hours | aliases | prerequisites
_SKILLS = """
Programming Fundamentals|40|coding basics,programming|
Python|40|py,python3|Programming Fundamentals
Java|50|core java|Programming Fundamentals
C++|50|cpp|Programming Fundamentals
Data Structures|60|dsa,algorithms|Programming Fundamentals
Git|10|github,version control|
Linux|25|unix,shell scripting|
Networking|30|computer networks,tcp/ip|
SQL|30|mysql,postgresql,dbms,databases|
HTML|15|html5|
CSS|25|css3|HTML
JavaScript|45|js,es6|Programming Fundamentals,HTML
React|40|reactjs,react.js|JavaScript,CSS
Node.js|35|node,nodejs,express|JavaScript
REST APIs|20|api,rest,fastapi,flask|Programming Fundamentals
System Design|40||Data Structures,SQL
Statistics|40|maths,mathematics,probability|
Data Analysis|30|pandas,numpy|Python,Statistics
Data Visualization|20|power bi,tableau,matplotlib|Data Analysis
Machine Learning|60|ml|Python,Statistics
Deep Learning|60|dl,neural networks|Machine Learning
NLP|40|natural language processing|Deep Learning
Computer Vision|40|opencv,cv|Deep Learning
MLOps|35||Machine Learning,Docker
Big Data|40|spark,hadoop|Python,SQL
Security Fundamentals|30|cyber security,infosec|Networking
Ethical Hacking|50|penetration testing,pentest|Security Fundamentals,Linux
SIEM Monitoring|30|siem,splunk|Security Fundamentals
Cryptography|30||Security Fundamentals
Cloud Basics|30|aws,azure,gcp,cloud computing|Networking,Linux
Docker|20|containers|Linux
Kubernetes|35|k8s|Docker
CI/CD|20|jenkins,github actions|Git
Terraform|25|infrastructure as code,iac|Cloud Basics
Kotlin|35||Programming Fundamentals
Android|50|android studio|Kotlin
Swift|40||Programming Fundamentals
iOS|50|swiftui,xcode|Swift
Flutter|45|dart|Programming Fundamentals
C Programming|40|c language,embedded c|Programming Fundamentals
Electronics|30|digital electronics,circuits|
Microcontrollers|40|arduino,esp32,stm32|C Programming,Electronics
RTOS|35|freertos|Microcontrollers
IoT Protocols|25|mqtt,iot|Networking,Microcontrollers
"""
SKILLS = {}
for line in _SKILLS.strip().splitlines():
    n, h, a, p = line.split("|")
    SKILLS[n] = {"hours": int(h), "aliases": [x for x in a.split(",") if x], "prereq": [x for x in p.split(",") if x]}

# domain | role | interest keywords | skills (most important first) | beginner project | advanced project
_CAREERS = """
Software Development|Frontend Developer|websites design ui web|JavaScript,React,HTML,CSS,Git|Personal portfolio site|Dashboard with live API data
Software Development|Backend Developer|servers logic web apis|REST APIs,SQL,Python,Data Structures,Git,System Design|To-do REST API|Booking service with authentication
Software Development|Full Stack Developer|websites apps web products|JavaScript,React,Node.js,SQL,REST APIs,Git|Notes app|E-commerce store
AI/ML|Machine Learning Engineer|ai prediction models maths|Python,Machine Learning,Deep Learning,Statistics,MLOps|House price predictor|Deployed recommendation system
AI/ML|NLP Engineer|ai language chatbots text|Python,NLP,Deep Learning,Machine Learning|Spam classifier|Domain question answering bot
AI/ML|Computer Vision Engineer|ai images video cameras|Python,Computer Vision,Deep Learning,Machine Learning|Digit recogniser|Attendance system using faces of consenting volunteers
Data Science|Data Analyst|data charts business reports|SQL,Data Analysis,Data Visualization,Statistics|Student marks dashboard|Sales insights report
Data Science|Data Scientist|data research prediction maths|Python,Statistics,Machine Learning,Data Analysis,SQL|Exploratory study of a public dataset|Customer churn model
Data Science|Data Engineer|data pipelines databases scale|SQL,Python,Big Data,Cloud Basics,Docker|CSV to database pipeline|Scheduled cloud data pipeline
Cybersecurity|Security Analyst|security monitoring defence|Security Fundamentals,SIEM Monitoring,Networking,Linux|Log analyser|Home lab with alerting
Cybersecurity|Penetration Tester|security hacking testing|Ethical Hacking,Networking,Linux,Python|Audit your own lab VM|Full report on a legal practice lab
Cybersecurity|Security Engineer|security encryption systems|Cryptography,Security Fundamentals,Cloud Basics,Python|Password strength checker|Secure file sharing app
Cloud and DevOps|Cloud Engineer|cloud servers infrastructure|Cloud Basics,Linux,Networking,Terraform,Docker|Host a static site|Auto scaling web app
Cloud and DevOps|DevOps Engineer|automation deployment servers|CI/CD,Docker,Kubernetes,Linux,Git,Cloud Basics|Containerise an app|Full deployment pipeline
Cloud and DevOps|Site Reliability Engineer|reliability monitoring automation|Linux,Kubernetes,Python,System Design,Cloud Basics|Uptime monitor|Self healing cluster demo
Mobile Development|Android Developer|mobile apps phone android|Kotlin,Android,REST APIs,Git|Calculator app|Expense tracker with sync
Mobile Development|iOS Developer|mobile apps phone apple|Swift,iOS,REST APIs,Git|Habit tracker|News reader with offline mode
Mobile Development|Cross Platform Developer|mobile apps phone multiplatform|Flutter,REST APIs,SQL,Git|Weather app|Food ordering app
IoT and Embedded Systems|Embedded Systems Engineer|hardware electronics firmware|C Programming,Microcontrollers,RTOS,Electronics|LED controller|Multitasking sensor firmware
IoT and Embedded Systems|IoT Developer|hardware sensors smart devices|Microcontrollers,IoT Protocols,Python,Cloud Basics|Temperature logger|Smart home system
IoT and Embedded Systems|Robotics Engineer|robots hardware automation|Microcontrollers,C++,Python,Electronics,Computer Vision|Line follower robot|Object tracking robot
"""
CAREERS = {}
for line in _CAREERS.strip().splitlines():
    d, r, i, s, p1, p2 = line.split("|")
    CAREERS[r] = {"domain": d, "interests": i, "skills": s.split(","), "projects": [p1, p2]}

# One-sentence description per skill. These feed the MiniLM skill embeddings (embeddings.py / skill_matcher.py)
# so that related wording ("building websites") can be matched to skills. Edit freely.
SKILL_DESCRIPTIONS = {
    "Programming Fundamentals": "Core programming concepts: variables, loops, conditions, functions and problem solving.",
    "Python": "General purpose programming language used for scripting, automation, data science and backend development.",
    "Java": "Object oriented programming language used for enterprise backends and Android.",
    "C++": "Compiled object oriented language for systems, games and performance critical software.",
    "Data Structures": "Arrays, linked lists, trees, graphs, hash tables and the algorithms that work on them.",
    "Git": "Version control for tracking code changes, branching and collaborating on GitHub.",
    "Linux": "Unix like operating system, command line, shell scripting and server administration.",
    "Networking": "How computers communicate: TCP/IP, DNS, HTTP, routing and network protocols.",
    "SQL": "Querying and managing relational databases using tables, joins and queries.",
    "HTML": "Markup language that structures the content of web pages.",
    "CSS": "Style sheets for layout, colour and responsive design of web pages.",
    "JavaScript": "Programming language of the web for interactive websites and frontend development.",
    "React": "JavaScript library for building web user interfaces from reusable components.",
    "Node.js": "JavaScript runtime for building server side applications and web servers.",
    "REST APIs": "Designing and consuming web APIs over HTTP with endpoints and JSON, using frameworks like Flask or FastAPI.",
    "System Design": "Designing scalable software architecture: databases, caching, load balancing and services.",
    "Statistics": "Probability, distributions, hypothesis testing and the mathematics behind data analysis.",
    "Data Analysis": "Cleaning, exploring and summarising datasets with pandas and numpy.",
    "Data Visualization": "Presenting data as charts and dashboards with Power BI, Tableau or matplotlib.",
    "Machine Learning": "Training models that learn patterns from data for prediction and classification.",
    "Deep Learning": "Neural networks with many layers for images, text and speech.",
    "NLP": "Natural language processing: machines understanding text, language models and chatbots.",
    "Computer Vision": "Teaching machines to understand images and video, object detection and OpenCV.",
    "MLOps": "Deploying, monitoring and maintaining machine learning models in production.",
    "Big Data": "Processing very large datasets with distributed systems such as Spark and Hadoop.",
    "Security Fundamentals": "Core cybersecurity concepts: threats, vulnerabilities, authentication and defence.",
    "Ethical Hacking": "Authorised penetration testing to find and report security weaknesses.",
    "SIEM Monitoring": "Security monitoring, log analysis and incident alerts using SIEM tools such as Splunk.",
    "Cryptography": "Encryption, hashing, digital signatures and secure key management.",
    "Cloud Basics": "Cloud computing on AWS, Azure or GCP: virtual machines, storage and deployment.",
    "Docker": "Packaging applications into containers for consistent deployment.",
    "Kubernetes": "Orchestrating and scaling containerised applications across clusters.",
    "CI/CD": "Automating build, test and deployment pipelines with Jenkins or GitHub Actions.",
    "Terraform": "Infrastructure as code for provisioning cloud resources declaratively.",
    "Kotlin": "Modern programming language for Android app development.",
    "Android": "Building mobile apps for Android phones with Android Studio.",
    "Swift": "Apple's programming language for iPhone and Mac apps.",
    "iOS": "Building apps for iPhone and iPad with Xcode and SwiftUI.",
    "Flutter": "Cross platform mobile framework using Dart to build Android and iOS apps from one codebase.",
    "C Programming": "Low level procedural programming language used for embedded systems and operating systems.",
    "Electronics": "Digital and analog circuits, components and hardware fundamentals.",
    "Microcontrollers": "Programming small embedded boards such as Arduino, ESP32 and STM32.",
    "RTOS": "Real time operating systems that schedule tasks on embedded devices.",
    "IoT Protocols": "Communication protocols such as MQTT that connect smart devices and sensors.",
}
