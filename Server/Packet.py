def object_items_to_packets(object_items):
    packet_list = []
    for name, obj in object_items:
        object_packet = {
            "name": name,
            "transform": obj.transform,
            "model_fp": obj.model_file_path,
            "texture_fp": obj.texture_file_path,
        }
        packet_list.append(object_packet)
    return packet_list