import json
import socket

with open("./server_config.json", 'r') as file:
    contents = json.loads(file.read())

class Client:
    def __init__(self):
        self.host = contents["client_host"]
        self.port = contents["server_host"]
    
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # IPv4 UDP socket

    def close(self):
        self.client_socket.close()

    def send(self, message, printing=False):
        self.client_socket.sendto(message, (self.host, self.port))
        data, addr = self.client_socket.recvfrom(4096)
        if printing:
            print(f"Response from server: {data.decode()}")
        return data

    def parse_data(self, data):
        world_data_str = data.decode().replace("'", "\"")
        world_data = json.loads(world_data_str)
        return world_data

if __name__ == '__main__':
    username = "TreeWonTwoToFor"
    client = Client()
    client.send(bytes(f"{username} - JOIN", "utf-8"))
    world_data_bytes = client.send(bytes(f"{username} - UPDATE", "utf-8"))
    
    client.close()