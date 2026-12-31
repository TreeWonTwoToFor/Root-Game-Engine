# General libraries
import pygame
import os
import math

# Testing
import cProfile
import pstats

# Project files
from Engine import Draw
from Engine import Object
from Engine import SceneManager
from Engine import LaunchSettings

# server files/libraries
import threading
from Server import Server
from Server import Client
from Server import Packet

# pull the general settings
settings = LaunchSettings.get_settings()
mode              = settings["mode"]
scene_name        = settings["scene_name"]
TPS               = settings["TPS"]
resolution        = settings["resolution"]
mouse_control     = settings["mouse_control"]
mouse_sensitivity = settings["mouse_sensitivity"]
frame_count       = settings["frame_count"]
debug             = settings["debug"]

Draw.culling_coloring    = settings["culling_coloring"]
Draw.frustum_culling     = settings["frustum_culling"]
Draw.back_culling        = settings["back_culling"]
Draw.lighting            = settings["lighting"]
Draw.homemade_rasterizer = settings["homemade_rasterizer"]

server_host = settings["server_host"]
server_port = settings["server_port"]
client_host = settings["client_host"]
client_port = settings["client_port"]
username    = settings["client_username"]

clock = pygame.time.Clock()

# load in the scene
scene = SceneManager.load_scene("./Assets/Scenes/" + scene_name)
game_camera        = scene[0]
server_object_dict = scene[1]
scene_actions      = scene[2]
background_color   = scene[3]
light_sources      = scene[4]
dt = 0.016 # presumes 60 FPS, but gets recalculated every frame

client_object_dict = {}

# one time run operations
match scene_name:
    case "rubiks_cube.rsc":
        Draw.lighting = False # makes the colors more vibrant
        LaunchSettings.GameFile.scramble(list(server_object_dict.values()))

def iterate():
    global running, dt

    game_file = LaunchSettings.GameFile

    object_items = iterate_server(game_file, dt)
    object_packets = Packet.object_items_to_packets(object_items)
    running = iterate_client(game_file, object_packets, running, dt)
    dt = round(clock.tick(TPS) * 0.001, 4)

def iterate_server(GameFile, dt):
    # NOTE: I want to have an isolated server also be able to control running

    game_logic = GameFile.game_logic

    # object update
    for action in scene_actions:
        match action[0]:
            case "translate": action[1].translate([val*dt for val in action[2]])
            case "scale": action[1].scale([val*dt for val in action[2]])
            case "rotate": action[1].rotate(action[2], action[3] * dt)
            case "orbit": action[1].orbit(action[2], action[3] * dt, action[4])
    object_list = list(server_object_dict.values())
    game_logic(object_list)
    return server_object_dict.items()

def iterate_client(GameFile, object_packets, running, dt):
    global client_object_dict

    game_function   = GameFile.player_movement
    update_function = GameFile.player_movement_update
    ui_logic        = GameFile.ui_logic

    # reconstruct the objects from the packet information
    for object_name in object_packets.keys():
        packet = object_packets[object_name]
        if object_name in client_object_dict:
            # just update the transform
            client_object_dict[object_name].transform = packet["transform"]
        else:
            # need to create a new object
            new_obj = Object.Object(packet["model_fp"], packet["texture_fp"])
            new_obj.transform = packet["transform"]
            client_object_dict[object_name] = new_obj
        client_object_dict[object_name].update(True)
    object_list = list(client_object_dict.values())

    # game update
    for event in pygame.event.get():
        if event.type == pygame.QUIT or game_function(screen, event):
            # this is a little unintuitive, but since game_function
            #   handles the escape key, it returns True when ESC
            #   is pressed. It updates the keyboard when called.
            # also, we include screen for screenshot capabilities
            running = False
    # the player movement needs to be checked every frame, and not just when a key changes.
    update_function(game_camera, mouse_control, mouse_sensitivity, object_list, dt)

    # visual update
    screen.fill(background_color)
    depth_buffer = [math.inf] * (screen.get_width() * screen.get_height())
    Draw.draw_frame_poly(screen, depth_buffer, game_camera, object_list, light_sources, debug, clock)
    ui_logic(ui_layer, False)
    pygame.display.update()

    return running

def initialize_client():
    global screen, ui_layer, depth_buffer
    screen = pygame.display.set_mode(resolution)
    ui_layer = pygame.display.set_mode(resolution, pygame.RLEACCEL)
    depth_buffer = []
    pygame.event.set_grab(mouse_control)
    pygame.mouse.set_visible(not mouse_control)

    # title the window
    clean_title = ""
    split_title = scene_name.split('.')[0].split('_')
    for token in split_title:
        clean_title += token.capitalize() + " "
    clean_title = clean_title.strip()
    pygame.display.set_caption(clean_title)

match mode:
    case "normal":
        initialize_client()
        running = True
        while running:
            iterate()
    case "server":
        server = Server.Server(server_host, server_port)
        x = threading.Thread(target=server.run, args=())
        x.start()
        running = True
        while running:
            object_items = iterate_server(LaunchSettings.GameFile, dt)
            object_packets = Packet.object_items_to_packets(object_items)
            server.world_data = str(object_packets)
            dt = round(clock.tick(TPS) * 0.001, 4)
        server.close()
    case "client":
        initialize_client()
        client = Client.Client(client_host, client_port)
        client.send(bytes(f"{username} - JOIN", "utf-8"))
        running = True
        while running:
            data = client.send(bytes(f"{username} - UPDATE", "utf-8"))
            world_data = client.parse_data(data)
            running = iterate_client(LaunchSettings.GameFile, world_data, running, dt)
            dt = round(clock.tick(TPS) * 0.001, 4)
    case "testing":
        with cProfile.Profile() as pr:
            running = True
            for i in range(frame_count):
                if running:
                    iterate()
        stats = pstats.Stats(pr)
        stats.sort_stats(pstats.SortKey.TIME).print_stats(10)
    case "render":
        # creates an empty folder, named 'render'
        current_path = os.getcwd()
        render_path = current_path + "/render/"
        if not os.path.isdir(render_path):
            os.mkdir(render_path)
        else:
            for file in os.listdir(render_path):
                file_path = os.path.join(render_path, file)
                if os.path.isfile(file_path):
                    try:
                        os.remove(file_path)
                    except OSError as e:
                        print(f"Error removing {file_path}: {e}")
        # iterates for the given number of frames, saving each frame as a file.
        debug = False # ensures that only the world is being drawn
        running = True
        frame_digits = len(str(frame_count))
        for i in range(frame_count):
            if running:
                iterate()
                dt = 0.016 # forces 60 FPS for rendering
                number = f"{i:0{frame_digits}}"
                pygame.image.save(screen, "render/frame" + number + ".png")