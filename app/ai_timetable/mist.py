
from mistralai import Mistral

api_key = "0VsTdBXTUYxrE5rf9QkEqPN4wRwSIzlF"

client = Mistral(api_key=api_key)

chat_response = client.agents.complete(
    agent_id="ag:206822d1:20250412:timely-ai:39b47eee",
    messages=[
        {
            "role": "user",
            "content": '''Generate a even sem for sem 4 and sem 6 timetable from the LTP provided ensure that the ltp is statisfied and  the result matches neatly :
{
"sem_4": {
"semester": "Fourth",
"subjects": [
{
"name": "Discrete Mathematics and Graph Theory",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Data Structure and Program Design",
"lectures": 3,
"tutorials": 1,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Database Managements Systems",
"lectures": 3,
"tutorials": 1,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Computer Networks",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Theory of Computation",
"lectures": 3,
"tutorials": 1,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "System Programming",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Data Structure and Program Design-Lab",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "PCC-CS",
"type": "Lab"
},
{
"name": "Database Managements Systems-Lab",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "PCC-CS",
"type": "Lab"
},
{
"name": "Computer Workshop-II (Python)",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "PCC-CS",
"type": "Lab"
}
]
},
"sem_6": {
"semester": "Sixth",
"subjects": [
{
"name": "Compiler Design",
"lectures": 4,
"tutorials": 0,
"practicals": 0,
"category": "PCC-CS",
"type": "Theory"
},
{
"name": "Compiler Design -Lab",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "PCC-CS",
"type": "Lab"
},
{
"name": "Elective-II",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "PEC-CS",
"type": "Theory"
},
{
"name": "Elective-III",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "PEC-CS",
"type": "Theory"
},
{
"name": "Open Elective-I",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "OEC",
"type": "Theory"
},
{
"name": "Professional Skills Lab II",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "PCC-CS",
"type": "Lab"
},
{
"name": "Hardware Lab",
"lectures": 0,
"tutorials": 0,
"practicals": 2,
"category": "ESC",
"type": "Lab"
},
{
"name": "Mini Project",
"lectures": 0,
"tutorials": 0,
"practicals": 6,
"category": "PROJ-CS",
"type": "Lab"
},
{
"name": "Economics of IT Industry",
"lectures": 2,
"tutorials": 0,
"practicals": 0,
"category": "HSMC",
"type": "Theory"
}
]
},
"sem_8": {
"semester": "Eighth",
"subjects": [
{
"name": "Industry Project/Project",
"lectures": 0,
"tutorials": 0,
"practicals": 16,
"category": "Professional Core Course",
"type": "Lab"
},
{
"name": "Program Elective*-VI/MOOC",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "Professional Core Course",
"type": "Theory"
},
{
"name": "Program Elective*-VII MOOC",
"lectures": 3,
"tutorials": 0,
"practicals": 0,
"category": "Professional Core Course",
"type": "Theory"
}
]
}
}.

''',
        },
    ],
)
print(chat_response.choices[0].message.content)

