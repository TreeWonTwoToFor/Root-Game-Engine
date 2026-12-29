import copy
import math
import numpy
import pygame

from Engine import Helper
from Engine import ViewFrustum
from Engine import Rasterizer

frustum_planes = None
camera_pos = None

# 'main' funtion of draw
def draw_frame_poly(screen, depth_buffer, camera, obj_list, light_list, debug, clock):
    global camera_pos, frustum_planes
    # remove unnecessary deatil from the camera
    current_camera = ((camera.point[0], camera.point[1], camera.point[2]),
                        (camera.angle[0], camera.angle[1], camera.angle[2]))
    # the camera position has changed since the last frame
    if camera_pos != current_camera:
        frustum_planes = ViewFrustum.get(screen, camera)
        camera_pos = current_camera
    draw_polygons(screen, depth_buffer, camera, obj_list, light_list)
    if debug: 
        camera.show_pos(screen, round(clock.get_fps(), 2))

def draw_polygons(screen, depth_buffer, camera, obj_list, light_list):
    # get screen information
    screen_size = (screen.get_width(), screen.get_height())
    screen_buffer = memoryview(screen.get_buffer())
    # remove objects that are completely outside our view
    # FIXME something about the frustum culling isn't properly aligned with the camera view
    #culled_obj_list = frustum_culling(obj_list)
    culled_obj_list = obj_list
    if not homemade_rasterizer:
        poly_list = []
        for obj in culled_obj_list:
            poly_list = poly_list + obj.model
        poly_list = sort_polygons(camera, poly_list, False)
        for poly in poly_list:
            direction_vector = [
                camera.point[0] - poly[0][0][0],
                camera.point[1] - poly[0][0][1],
                camera.point[2] - poly[0][0][2]]
            # back culling
            if not obj.is_local and back_culling and Helper.array_dp(direction_vector, poly[1]) < 0:
                continue
            # lighting
            if lighting:
                light_value = calculate_lighting(poly, light_list)
            else:
                light_value = 1
            # draw polygons onto the screen
            rasterize(
                poly, 
                camera, 
                screen, screen_buffer, screen_size, depth_buffer, 
                obj, light_value
            )
    else:
        for obj in culled_obj_list:
            poly_list = obj.model
            if not homemade_rasterizer:
                # Painter's Algorithm
                poly_list = sort_polygons(camera, poly_list, obj.is_local)
            for poly in poly_list:
                direction_vector = [
                    camera.point[0] - poly[0][0][0],
                    camera.point[1] - poly[0][0][1],
                    camera.point[2] - poly[0][0][2]]
                # back culling
                if not obj.is_local and back_culling and Helper.array_dp(direction_vector, poly[1]) < 0:
                    continue
                # lighting
                if lighting:
                    light_value = calculate_lighting(poly, light_list)
                else:
                    light_value = 1
                # draw polygons onto the screen
                rasterize(
                    poly, 
                    camera, 
                    screen, screen_buffer, screen_size, depth_buffer, 
                    obj, light_value
                )

def sort_polygons(camera, poly_list, in_local_space, offset=(0,0,0)):
    output_list = []
    for poly in poly_list:
        centroid = [0,0,0]
        for vertex in poly[0]:
            for i in range(3): centroid[i] += vertex[i]
        for i in range(len(centroid)):
            centroid[i] = centroid[i] / len(poly[0])
        if not in_local_space:
            distance = math.sqrt(
                (camera.point[0] - centroid[0])**2
                +(camera.point[1] - centroid[1])**2
                +(camera.point[2] - centroid[2])**2)
        else:
            distance = math.sqrt(
                (centroid[0])**2
                +(centroid[1])**2
                +(centroid[2])**2)
        output_list.append([poly, distance])
    # sort based on how far the centroid is from the camera
    sorted_list = sorted(output_list, key=lambda row: row[1], reverse=True)
    final_list = []
    for poly in sorted_list:
        final_list.append(poly[0])
    return final_list

def frustum_culling(obj_list):
    global frustum_planes
    culled_obj_list = []
    for obj in obj_list:
        out_of_bounds = False
        if frustum_culling:
            for plane in frustum_planes:
                if ViewFrustum.aabb_outside_plane(plane, obj.aabb_min, obj.aabb_max):
                    out_of_bounds = True
                    break
        if not out_of_bounds or obj.is_local:
            culled_obj_list.append(obj)
    return culled_obj_list

def calculate_lighting(poly, light_list):
    light_value = 0
    for light in light_list:
        light_pos = light[0]
        light_str = light[1]
        color_mod = Helper.array_dp(light_pos, poly[1])/Helper.vector_magnitude(light_pos)
        if color_mod < 0: color_mod = 0
        light_value += (color_mod*(light_str/100))
    if light_value < 0.1: light_value = 0.1
    return light_value

def rasterize(poly, camera, screen, screen_buffer, screen_size, depth_buffer, obj, light_value):
    texture = obj.texture
    is_local = obj.is_local
    # perspective_poly format:
    # index 0 and 1 are for xy position, 2 is depth, 3 and 4 are uv values
    perspective_poly = []
    uv_values = poly[2]
    for i in range(len(poly[0])):
        point = poly[0][i]
        if is_local:
            projected_point = Helper.local_space_projection(screen, point)
        else:
            # this is the normal case
            projected_point = Helper.perspective_projection(screen, point, camera)
        screen_pos = projected_point[0]
        depth = projected_point[1]
        perspective_poly.append([int(screen_pos[0]), int(screen_pos[1]), depth] + uv_values[i])
    if homemade_rasterizer:
        # the current rasterizer doesn't have the proper uv information to be
        #     able to use triangle clipping. so, it's currently ignored
        Rasterizer.draw_polygon(
            screen_buffer, screen_size, depth_buffer, 
            perspective_poly, texture, light_value
        )
    else:
        poly_points = [pt[:2] for pt in perspective_poly]
        # 'short' triangle simply means that the clipped triangle is a new perfect triangle
        short_triangle = False
        for point in poly_points:
            x = point[0]
            y = point[1]
            if x < 0 or y < 0 or x > screen_size[0] or y > screen_size[1]:
                short_triangle = True
        clipped_points = copy.deepcopy(poly_points)
        # are there/how many vertices are outside of the screen?
        if not is_local:
            clipped_points = triangle_clipping(clipped_points, screen_size)
        poly_list = []
        match len(clipped_points):
            case 0:
                # no work to do, just use poly_points
                pass
            case 3:
                # we have a perfectly new triangle, so just use those vertices with new uv values
                poly_points = clipped_points
            case 4:
                # use a fan algorithm to make new triangles
                for i in range(len(clipped_points)-2):
                    poly_list.append([clipped_points[0], clipped_points[i+1], clipped_points[i+2]])
                #poly_list.append(clipped_points[0:3])
                #poly_list.append(clipped_points[1:4])
        # picking color
        base_color = [255, 255, 255]
        if culling_coloring:
            short_triangle_color = [0, 255, 0]
            color_list = [(255,0,0), (0,0,255), (255,255,0), (0,255,255), (255,0,255)]
        else:
            short_triangle_color = base_color
            color_list = [base_color]*5
        # drawing the polygon
        if len(poly_list) == 0:
            if short_triangle:
                base_color = short_triangle_color
            lit_color = [x * light_value for x in base_color]
            pygame.draw.polygon(screen, lit_color, poly_points)
        else:
            for i in range(len(poly_list)):
                lit_color = [x * light_value for x in color_list[i]]
                pygame.draw.polygon(screen, lit_color, poly_list[i])
            
def triangle_clipping(poly_points, screen_size):
    clipped_vertices = []
    for i in range(len(poly_points)):
        pt = poly_points[i]
        x, y = pt[0], pt[1]
        left_cond = x <= 0
        right_cond = x >= screen_size[0]
        above_cond = y <= 0
        below_cond = y >= screen_size[1]
        bool_list = numpy.array([left_cond, right_cond, above_cond, below_cond])
        clipped_vertices.append(bool_list)
    clipped_new_poly_verticies = []

    # occasionally, it's necessary to do some extra work if
    #   two lines clip the screen, and one is completely out.
    # This happens becuase when the two lines don't clip the 
    #   same part of the screen, it needs more points
    #   to properly make all the tris to cover the same section
    #   that the old triangle covered
    clip_case_list = [0,0,0]

    new_poly = []
    for i in range(len(clipped_vertices)):
        first_index = i
        second_index = i+1
        if second_index == len(clipped_vertices):
            second_index = 0
        first_clip = clipped_vertices[first_index]
        second_clip = clipped_vertices[second_index]
        if not (first_clip | second_clip).any():
            # trivial accept, so just return that point
            clip_case_list[0] += 1
        elif (first_clip & second_clip).any():
            # we know that this full line segment it outside of the screen, so we should reject it.
            clip_case_list[1] += 1
        else:
            # the line crosses the screen somewhere
            clip_case_list[2] += 1

            first_pt = poly_points[first_index]
            second_pt = poly_points[second_index]
            x1, y1 = first_pt[0], first_pt[1]
            x2, y2 = second_pt[0], second_pt[1]

            # determining which points needs to be clipped
            if first_clip.any():
                clip = first_clip
                x, y = x1, y1
            else:
                clip = second_clip
                x, y = x2, y2

            # FIXME: this is bad, because it presumes that a line will always clip the left/right
            #       side of the screen first.
            if clip[0]: # left
                if x1 == x2: continue
                t = (0 - x1)/(x2-x1) # 0 as in left x value
                x = 0
                y = y1 + t * (y2 - y1)
            elif clip[1]: # right
                if x1 == x2: continue
                t = (screen_size[0] - x1)/(x2-x1)
                x = screen_size[0]
                y = y1 + t * (y2 - y1)
            elif clip[2]: # up
                if y1 == y2: continue
                t = (0 - y1)/(y2-y1)
                x = x1 + t * (x2 - x1)
                y = 0
            elif clip[3]: # down
                if y1 == y2: continue
                t = (screen_size[1] - y1)/(y2-y1)
                x = x1 + t * (x2 - x1)
                y = screen_size[1]

            # ordering matters in order to keep proper winding
            if clip is first_clip:
                new_poly.append((x,y))
                clipped_new_poly_verticies.append(first_clip)
                if (x2, y2) not in new_poly:
                    new_poly.append((x2,y2))
                    clipped_new_poly_verticies.append(second_clip)
            else:
                if (x1, y1) not in new_poly:
                    new_poly.append((x1,y1))
                    clipped_new_poly_verticies.append(first_clip)
                new_poly.append((x,y))
                clipped_new_poly_verticies.append(second_clip)

    # if we have one OoB line, and two clipped lines, then we need to find new points
    if clip_case_list == [0,1,2]:
        # left, right, top, bottom
        cv = clipped_new_poly_verticies
        clip_list = [cv[i] & cv[(i+1)%len(cv)] for i in range(len(cv))]
        # if we have any matching clips, then it's an already handled case
        good_case = False
        for i in range(len(cv)):
            clip_a = cv[i]
            clip_b = cv[(i+1)%len(clip_list)]
            # FIXME - detecting a 'normal' case, where we can just make one new triangle,
            #       is very difficult for some reason ig
            # the array equal thing is bad, because this case can occur w/ (F T T F) and (F T F F)
            if clip_a.any() and clip_b.any() and numpy.array_equal(clip_a, clip_b):
                good_case = True
        if good_case:
            # no work necessary
            pass
        else:
            screen_clips = [clip for clip in cv if clip.any()]
            clipped_edges = screen_clips[0] | screen_clips[1]
            if (clipped_edges[0] and clipped_edges[1]) or (clipped_edges[2] and clipped_edges[3]):
                # we have the two screen corner case
                if clipped_edges[0] and clipped_edges[1]:
                    # left and right
                    if clipped_edges[2]: # top
                        S1, S2 = (0, 0), (screen_size[0], 0)
                    elif clipped_edges[3]: # bottom - should be a tuatology
                        S1, S2 = (0, screen_size[1]), (screen_size[0], screen_size[1])
                elif clipped_edges[2] and clipped_edges[3]:
                    # top and bottom
                    if clipped_edges[0]: # left
                        S1, S2 = (0, 0), (0, screen_size[1])
                    elif clipped_edges[1]:
                        S1, S2 = (screen_size[0], 0), (screen_size[1], screen_size[1])
                print('\n', new_poly)
                # insert S# into the polygon
                s_index = 0
                for i in range(3):
                    if clip_list[i].any():
                        s_index = i+1
                new_poly.insert(s_index, S1)
                new_poly.insert(s_index+1, S2)
                print(cv, '\n ', clip_list, '\n ', clipped_edges, '\n ', new_poly)
            else:
                # one screen conrer case
                if clipped_edges[0] and clipped_edges[2]:
                    # top left
                    S = (0,0)
                elif clipped_edges[0] and clipped_edges[3]:
                    # bottom left
                    S = (0,screen_size[1])
                elif clipped_edges[1] and clipped_edges[2]:
                    # top right
                    S = (screen_size[0],0)
                elif clipped_edges[1] and clipped_edges[3]:
                    # bottom right
                    S = screen_size
                # insert S into the polygon
                s_index = 0
                for i in range(3):
                    #try:
                    if clip_list[i].any():
                        s_index = i+1
                    #except IndexError:
                    #    print(poly_points, new_poly)
                    #    raise ValueError
                new_poly.insert(s_index, S)

    return new_poly
