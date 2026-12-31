import math
import numpy

from Engine import Parser
from Engine import Rasterizer

class Object:
    def __init__(self, model, texture):
        # NOTE: This model is assumed to be centered around the origin.
        if type(model) == str:
            model = get_model_from_fp(model)
        self.model = remove_reference(model)
        self.transformed_model = None
        self.transform = {
            "position": [0,0,0],
            "rotation": [1,0,0,0], # x, y, z, theta
            "scale":    [1,1,1]
        }
        self.center_point = [0,0,0]
        self.is_local = False
        if texture != None:
            self.texture = Rasterizer.load_texture(texture)
        self.update(True)

    def update(self, change_cp):
        self.transformed_model = remove_reference(self.model)
        # fix center point for stuff like orbiting
        if change_cp: self.update_center_point()
        # model transform
        self.scale_helper()
        self.rotate_helper()
        self.translate_helper()
        # bounding box
        aabb = get_bounding_box(self)
        self.collision_box = aabb[0]
        self.collision_values = aabb[1]
        # place bounds on the object transform
        vector = numpy.array(self.transform["rotation"][:3])
        magnitude = numpy.linalg.norm(vector)
        unit_vector = vector / magnitude
        unit_vector = [float(x) for x in unit_vector]
        self.transform["rotation"] =  list(unit_vector)  + [self.transform["rotation"][-1] % (math.pi*2)]

    def update_center_point(self):
        aabb = get_bounding_box(self)
        avg_x = (aabb[1][0] + aabb[1][3]) / 2
        avg_y = (aabb[1][1] + aabb[1][4]) / 2
        avg_z = (aabb[1][2] + aabb[1][5]) / 2
        self.center_point = (avg_x, avg_y, avg_z)

    def translate(self, translation_vector):
        for i in range(3):
            self.transform["position"][i] += translation_vector[i]
        self.update(True)

    # this function has to be global for the sake of keeping the base transform at [1,1,1]
    def scale(self, scale_vector):
        self.transform["scale"] = scale_vector
        self.update(False)

    def rotate(self, rotation_vector, angle):
        for i in range(3):
            self.transform["rotation"][i] += rotation_vector[i]
        self.transform["rotation"][-1] += angle
        self.update(False)

    def translate_helper(self):
        for poly in self.transformed_model:
            for point in poly[0]:
                for i in range(3):
                    point[i] = point[i] + self.transform["position"][i]
    
    def scale_helper(self):
        for poly in self.transformed_model:
            for point in poly[0]:
                for i in range(3):
                    point[i] = point[i] * self.transform["scale"][i]

    def rotate_helper(self, xyz=None, angle=None):
        if xyz is None:
            xyz = self.transform["rotation"][:3]
        if angle is None:
            angle = self.transform["rotation"][-1]
        axis  = numpy.array(xyz, dtype=float)
        axis /= numpy.linalg.norm(axis)
        c = numpy.cos(angle / 2.0)
        s = numpy.sin(angle / 2.0)
        x, y, z = axis * s
        # matrix based on quaternion math
        R = numpy.array([
            [1 - 2*(y*y + z*z), 2*(x*y - z*c),     2*(x*z + y*c)],
            [2*(x*y + z*c),     1 - 2*(x*x + z*z), 2*(y*z - x*c)],
            [2*(x*z - y*c),     2*(y*z + x*c),     1 - 2*(x*x + y*y)]
        ])
        all_points = numpy.array([point for poly in self.transformed_model for point in poly[0]], dtype=float)
        all_normals= numpy.array([poly[1] for poly in self.transformed_model], dtype=float)
        # rotate!
        centered_points = all_points - self.center_point
        rotated_points = centered_points @ R.T + self.center_point
        # rotated_points = all_points @ R.T
        rotated_normals = all_normals @ R.T
        # put all the rotated points back into the model structure
        idx_vertex = 0
        idx_normal = 0 
        for poly in self.transformed_model:
            n = len(poly[0])
            poly[0][:] = rotated_points[idx_vertex:idx_vertex+n].tolist()
            poly[1] = rotated_normals[idx_normal].tolist()
            idx_vertex += n
            idx_normal += 1

    def orbit(self, xyz, angle, oxyz=[0,0,0]):
        self.center_point = oxyz # makes the object rotate around the new origin, aka orbit
        self.rotate_helper(xyz, angle)
        # repeat from previous
        self.update_center_point() # undoes the rotation on the object
        self.rotate_helper(xyz, -angle) 

    def load_texture(self, texture):
        self.texture = Rasterizer.load_texture(texture)


def remove_reference(model):
    new_model = []
    for poly in model:
        new_vertex_list = []
        new_uv_list = []
        for i in range(len(poly[0])):
            vertex = poly[0][i]
            uv = poly[2][i]
            new_vertex = []
            for j in range(len(vertex)): # should always be 3
                vertex_val = vertex[j]
                new_vertex.append(vertex_val)
            new_vertex_list.append(new_vertex)
            new_uv = []
            for j in range(len(uv)): # should always be 2
                uv_val = uv[j]
                new_uv.append(uv_val)
            new_uv_list.append(new_uv)
        new_model.append([new_vertex_list, poly[1], new_uv_list])
    return new_model

def scale_old(og_model, x, y, z):
    model = remove_reference(og_model)
    scalar_list = [x,y,z]
    for poly in model:
        for point in poly[0]:
            for i in range(3):
                point[i] = (point[i]) * scalar_list[i]
    return model

def translate_old(og_model, x, y, z):
    model = remove_reference(og_model)
    scalar_list = [x,y,z]
    for poly in model:
        for point in poly[0]:
            for i in range(3):
                point[i] = point[i] + scalar_list[i]
    return model

def get_bounding_box(obj):
    model = obj.transformed_model
    max_x, max_y, max_z = model[0][0][0][0], model[0][0][0][1], model[0][0][0][2]
    low_x, low_y, low_z = model[0][0][0][0], model[0][0][0][1], model[0][0][0][2]
    for poly in model:
        for point in poly[0]:
            if point[0] > max_x: max_x = point[0]
            if point[0] < low_x: low_x = point[0]
            if point[1] > max_y: max_y = point[1]
            if point[1] < low_y: low_y = point[1]
            if point[2] > max_z: max_z = point[2]
            if point[2] < low_z: low_z = point[2]
    obj.aabb_min = (low_x, low_y, low_z)
    obj.aabb_max = (max_x, max_y, max_z)

    x_size = math.sqrt((max_x - low_x)**2)/2
    y_size = math.sqrt((max_y - low_y)**2)/2
    z_size = math.sqrt((max_z - low_z)**2)/2

    box_model = Parser.get_model("./Assets/Objects/cube.obj")
    box_model = scale_old(box_model, x_size, y_size, z_size)

    cp_full = [(low_x+max_x)/2, (low_y+max_y)/2, (low_z+max_z)/2]
    bb_model = translate_old(box_model, cp_full[0], cp_full[1], cp_full[2])
    bb_values = (low_x, low_y,low_z, max_x, max_y, max_z)
    return (bb_model, bb_values)

def get_model_from_fp(model_fp):
    return Parser.get_model(model_fp)