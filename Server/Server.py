import time
import json
import socket

with open("./server_config.json", 'r') as file:
    contents = json.loads(file.read())

class Server:
    def __init__(self):
        self.host = contents["server_host"]
        self.port = contents["server_port"]
    
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # IPv4 UDP socket
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # allow port reuse immediately after server shutdown
        server_socket.bind((self.host, self.port))
        print(f"Root-Engine UDP Server is online on {self.host}:{self.port}")

        self.server_socket = server_socket
        self.world_data = "no data"
        self.start_time = time.time()
        self.message_log = []
        self.player_list = {}

    def run(self, printing=False):
        while True:
            # receiving input
            data, addr = self.server_socket.recvfrom(4096)
            data_str = data.decode()
            data_list = data_str.split(" ")
            self.message_log.append(data_str)
            if printing:
                print(f"Received from {addr}: {data.decode()}")
            # processing input
            # USER - COMMAND_TYPE extra details
            user = data_list[0]
            message_type = data_list[2]
            message_content = " ".join(data_list[3:])
            match message_type:
                case "JOIN":
                    if user in self.player_list:
                        if printing:
                            print(f"{user} already exists.")
                        self.server_socket.sendto(bytes(f"{user} already exists.", "utf-8"), addr)
                    else:
                        self.player_list[user] = {
                            "address": 1,
                            "color": [255,255,255],
                        }
                        if printing:
                            print(f"{user} may join.")
                        self.server_socket.sendto(bytes(f"{user} may join.", "utf-8"), addr)
                case "UPDATE":
                    if printing:
                        print(f"{user} would like to update. Sending data...")
                    self.server_socket.sendto(bytes(self.world_data, "utf-8"), addr)

    def close(self):
        self.server_socket.close()

if __name__ == '__main__':
    server = Server()
    server.run()