"""Curated free learning resources and a lightweight YouTube watch-tracking component."""
from pathlib import Path
import streamlit.components.v1 as components

# Curated starter videos. Other skills receive a YouTube search link until a video is curated.
VIDEOS = {
    "Python": ("rfscVS0vtbw", "Python Full Course for Beginners", "freeCodeCamp.org"),
    "HTML": ("pQN-pnXPaVg", "HTML Full Course", "freeCodeCamp.org"),
    "CSS": ("1Rs2ND1ryYc", "CSS Tutorial - Full Course", "freeCodeCamp.org"),
    "JavaScript": ("PkZNo7MFNFg", "JavaScript Programming - Full Course", "freeCodeCamp.org"),
    "Java": ("grEKMHGYyns", "Java Programming for Beginners", "freeCodeCamp.org"),
    "SQL": ("HXV3zeQKqGY", "SQL Tutorial - Full Database Course", "freeCodeCamp.org"),
    "Git": ("RGOj5yH7evk", "Git and GitHub for Beginners", "freeCodeCamp.org"),
    "React": ("bMknfKXIFA8", "React Course - Beginner's Tutorial", "freeCodeCamp.org"),
}
COURSES = {
    "Python": ("Python for Everybody", "https://www.py4e.com/lessons"),
    "HTML": ("MDN Learn Web Development", "https://developer.mozilla.org/en-US/docs/Learn"),
    "CSS": ("MDN Learn CSS", "https://developer.mozilla.org/en-US/docs/Learn/CSS"),
    "JavaScript": ("JavaScript Algorithms and Data Structures", "https://www.freecodecamp.org/learn/javascript-algorithms-and-data-structures-v8/"),
    "Java": ("MOOC.fi Java Programming", "https://java-programming.mooc.fi/"),
    "SQL": ("SQLBolt interactive lessons", "https://sqlbolt.com/"),
    "Git": ("Atlassian Git Tutorials", "https://www.atlassian.com/git/tutorials"),
    "React": ("React Learn", "https://react.dev/learn"),
    "Cloud Basics": ("Microsoft Learn - Azure fundamentals", "https://learn.microsoft.com/training/azure/"),
    "Networking": ("Cisco Skills for All", "https://skillsforall.com/"),
    "Linux": ("Linux Journey", "https://linuxjourney.com/"),
    "Data Structures": ("OpenDSA", "https://opendsa-server.cs.vt.edu/"),
    "Machine Learning": ("Google Machine Learning Crash Course", "https://developers.google.com/machine-learning/crash-course"),
    "Docker": ("Docker Get Started", "https://docs.docker.com/get-started/"),
}

_player = components.declare_component("careerguide_youtube_player", path=str(Path(__file__).with_name("youtube_player")))

def video_for(skill):
    return VIDEOS.get(skill)

def course_for(skill):
    return COURSES.get(skill)

def search_url(skill):
    from urllib.parse import quote_plus
    return "https://www.youtube.com/results?search_query=" + quote_plus(skill + " tutorial free course")

def player(video_id, initial_seconds=0, key=None):
    return _player(video_id=video_id, initial_seconds=int(initial_seconds or 0), key=key, default=None)
