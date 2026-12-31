import json

from Logic import FlappyBird
from Logic import RubiksCube
from Logic import StandardMovement

with open("./settings.json", 'r') as file:
    settings = json.loads(file.read())

match settings["scene_name"]:
    case "flappy_bird.rsc": GameFile = FlappyBird
    case "rubiks_cube.rsc": GameFile = RubiksCube
    case _:                 GameFile = StandardMovement

def get_settings():
    return settings