'''
External Clipboard to exchange CPMF data between LightWave and Blender

Copyright (C) 2025 Yoshiaki Tazaki All Rights Reserved

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
'''

from hmac import new
import logging
import json
import sys
import subprocess
from datetime import datetime
import os
import tempfile

import mathutils

try:
  import lwsdk
except ImportError:
    raise Exception("The LightWave Python module could not be loaded.")

# ---------- Clipboard helpers ----------
try:
    import pyperclip
    def clipboard_copy(text): pyperclip.copy(text)
    def clipboard_paste(): return pyperclip.paste()
except Exception:
    def clipboard_copy(text):
        if sys.platform == 'darwin':
            p = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
            p.communicate(text.encode('utf-8'))
        elif sys.platform.startswith('linux'):
            p = subprocess.Popen(['xclip','-selection','clipboard'], stdin=subprocess.PIPE)
            p.communicate(text.encode('utf-8'))
        elif sys.platform.startswith('win'):
            cmd = ['powershell', '-NoProfile', '-Command', 'Set-Clipboard -Value ([Text.Encoding]::Utf8.GetString([Text.Encoding]::Utf8.GetBytes($input)))']
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            p.communicate(text.encode('utf-8'))
        else:
            raise RuntimeError('No clipboard method')

    def clipboard_paste():
        if sys.platform == 'darwin':
            return subprocess.check_output(['pbpaste']).decode('utf-8')
        elif sys.platform.startswith('linux'):
            return subprocess.check_output(['xclip','-selection','clipboard','-o']).decode('utf-8')
        elif sys.platform.startswith('win'):
            return subprocess.check_output(['powershell','-NoProfile','-Command','Get-Clipboard']).decode('utf-8')
        else:
            raise RuntimeError('No clipboard method')

# ---------- small helpers ----------
def get_cpmf_tempfile_path():
    temp_dir = tempfile.gettempdir()
    path = os.path.join(temp_dir, "cpmf_clipboard.json")
    return path

def write_tempfile(text, path=None):
    """Write text to path if provided; otherwise create in OS tempdir and return path."""
    if path:
        d = os.path.dirname(path)
        if d and not os.path.exists(d):
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                pass
        #with open(path, 'w', encoding='utf-8') as f:
        with open(path, 'w') as f:
            f.write(text)
        return os.path.abspath(path)
    else:
        timestamp = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
        fn = "CPMF_{}.json".format(timestamp)
        tmp = os.path.join(tempfile.gettempdir(), fn)
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
        return tmp

def read_tempfile(path):
    #with open(path, 'r', encoding='utf-8') as f:
    with open(path, 'r') as f:
        return f.read()

# ---------- (the other utility functions are the same as in the v1.5 code) ----------
# For brevity, core functions (coordinate conversion, material helpers, gatherers, etc.)
# are taken from the previous v1.5 implementation. We'll include them here verbatim
# so the addon is self-contained.
# ---------- Coordinate conversion helpers ----------
#
# Blender (Z-Up) -> LightWave (Y-Up)
B2L = mathutils.Matrix((
    (1.0, 0.0,  0.0), # x_rh
    (0.0, 0.0,  1.0), # z_rh
    (0.0, 1.0,  0.0), # y_rh
))
L2B = mathutils.Matrix((
    (1.0, 0.0,  0.0), # x_rh
    (0.0, 0.0,  1.0), # z_rh
    (0.0, 1.0,  0.0), # y_rh
))

# Modo (Y-Up, Right Hand) -> LightWave (Y-Up, Left Hand)
M2L = mathutils.Matrix((
    (1.0, 0.0,  0.0), # x_rh
    (0.0, 1.0,  0.0), # y_rh
    (0.0, 0.0, -1.0), #-z_rh
))
L2M = mathutils.Matrix((
    (1.0, 0.0,  0.0), # x_rh
    (0.0, 1.0,  0.0), # y_rh
    (0.0, 0.0, -1.0), #-z_rh
))

def mat3_mul_vec3(M, v):
    x = M[0][0] * v[0] + M[0][1] * v[1] + M[0][2] * v[2]
    y = M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2]
    z = M[2][0] * v[0] + M[2][1] * v[1] + M[2][2] * v[2]

    return mathutils.Vector((x, y, z))


# --- Vector conversion ---

def convert_vector_from_coord(vec, src_coord):
    if not src_coord:
        return mathutils.Vector(vec)
    key = src_coord.lower()
    v = mathutils.Vector(vec)
    if 'z_up_rh' in key:
        return mat3_mul_vec3(B2L, v)
    elif 'y_up_rh' in key:
        return mat3_mul_vec3(M2L, v)
    return v

def convert_quaternion_from_coord(q_in, src_coord):
    if not src_coord or 'y_up_lh' in src_coord.lower():
        return mathutils.Quaternion((q_in[0], q_in[1], q_in[2], q_in[3]))
    Rm = mathutils.Quaternion((q_in[0], q_in[1], q_in[2], q_in[3])).to_matrix().to_3x3()
    if 'z_up_rh' in src_coord.lower():
        Rb = B2L * Rm * L2B
    elif 'y_up_rh' in src_coord.lower():
        Rb = M2L * Rm * L2M
    else:
        return mathutils.Quaternion((q_in[0], q_in[1], q_in[2], q_in[3]))
    return Rb.to_quaternion()

# --- Transform conversion (Location / Rotation / Scale) ---
def convert_matrix_transform_from_coord(translation, rotation_quat, scale, src_coord):
    t = convert_vector_from_coord(translation, src_coord)
    q = convert_quaternion_from_coord(rotation_quat, src_coord)
    s = mathutils.Vector(scale)
    return t, q, s


# Clipboard class
class ClipboardData:
    def __init__(self):
        self.data = {
            'type': 'CPMF',
            'version': '1.0',
            'metadata': {
                'source_app': 'LightWave3D',
                'coordinate_system': 'y_up_lh',
                'unit_scale': 1.0,
                'timestamp': datetime.utcnow().isoformat() + 'Z'
            },
            'objects': []
        }
    
    def clear(self):
        self.data['objects'].clear()

    def is_empty(self):
        obj_datas = self.data.get('objects', [])
        if len(obj_datas) == 0:
            return True
        else:
            return False

    def get_mode(self):
        for obj_data in self.data.get('objects', []):
            return obj_data.get('type')
        return None

    # Main copy function
    def copy(self, external_clipboard='tempfile', mod_command=None):
        print('Copying to external clipboard: {}'.format(external_clipboard))

        # setup the accessor
        self.op = mod_command.editBegin(0, 0, lwsdk.OPLYR_FG)
        if not self.op:
            print >> sys.stderr, 'Failed to engage mesh edit operations!'
            return False
        
        self.surface_funcs = lwsdk.LWSurfaceFuncs()
        self.object_funcs = lwsdk.LWObjectFuncs()

        # mesh object data
        cobj = {
            'name': "Mesh",
            'type': 'MESH',
            'object_transform': {
                'translation': [0.0, 0.0, 0.0],
                'rotation_quat': [1.0, 0.0, 0.0, 0.0],
                'scale': [1.0, 1.0, 1.0]
            },
            'mesh': {}
        }

        # store all vertex maps
        self.setup_vmap_ids()

        # Query Existing Materials
        materials = self.copy_materials()
        if materials:
            cobj['mesh']['materials'] = materials

        # vertices
        positions = self.copy_vertices()
        if positions:
            cobj['mesh']['positions'] = positions

        # polygons
        polygons = self.copy_polygons()
        if polygons:
            cobj['mesh']['polygons'] = polygons

        uv_sets = self.extract_uv_sets()
        if uv_sets:
            cobj['mesh']['uv_sets'] = uv_sets

        self.data['objects'].append(cobj)

        self.op.done(self.op.state, lwsdk.EDERR_NONE, 0)
        print('Generated CPMF v1.0 data {}'.format(external_clipboard))

        try:
            txt = json.dumps(self.data, indent=4)
        except Exception as e:
            logging.error('Failed to dump JSON: {}'.format(e))
            return False

        # File
        if external_clipboard == 'tempfile':
            try:
                path = get_cpmf_tempfile_path()
                written = write_tempfile(txt, path)
                if written:
                    lwsdk.LWMessageFuncs().info('Copied to file: {}'.format(path), "")
            except Exception as e:
                lwsdk.LWMessageFuncs().error('Failed to write file: {}'.format(e), "")
                return False
        # Clipboard
        else:
            try:
                clipboard_copy(txt)
                lwsdk.LWMessageFuncs().info('Copied to OS clipboard', "")
            except Exception as e:
                lwsdk.LWMessageFuncs().error('Clipboard copy failed: {}'.format(e), "")
                # continue: maybe file write still possible

        return True
    
    # setup vertex map ids
    def setup_vmap_ids(self):
        self.vmap_uv_ids = []
        self.vmap_morph_ids = []
        self.vmap_weight_ids = []
        self.vmap_color_ids = []
        self.vmap_pick_ids = []
        for i in range(0, self.object_funcs.numVMaps(0)):
            type = self.object_funcs.vmapType(i)
            name = self.object_funcs.vmapName(0, i)
            print('Found VMap: {} Type: {}'.format(name, type))
            if type == lwsdk.LWVMAP_WGHT:
                self.vmap_weight_ids.append(name)
            elif type == lwsdk.LWVMAP_TXUV:
                self.vmap_uv_ids.append(name)
            elif type == lwsdk.LWVMAP_MORF:
                self.vmap_morph_ids.append(name)
            elif type == lwsdk.LWVMAP_SPOT:
                self.vmap_morph_ids.append(name)
            elif type == lwsdk.LWVMAP_RGB:
                self.vmap_color_ids.append(name)
            elif type == lwsdk.LWVMAP_RGBA:
                self.vmap_color_ids.append(name)
            elif type == lwsdk.LWVMAP_PICK:
                self.vmap_pick_ids.append(name)

    def index(self, id):
        return self.point_index[str(id)]

    # copy all materials
    def copy_materials(self):
        materials = []
        self.material_index = {}
        surface_id = self.surface_funcs.first()
        index = 0
        while surface_id:
            name = self.surface_funcs.name(surface_id)
            try:
                color = self.surface_funcs.getFlt(surface_id, lwsdk.SURF_COLR)
            except Exception:
                color = [0.8, 0.8, 0.8]
            mat = {
                'name': name,
                'base_color': [color[0], color[1], color[2]]
            }
            print('Material: {} Color: {}'.format(name, color))
            materials.append(mat)
            self.material_index[name] = index
            index += 1
            surface_id = self.surface_funcs.next(surface_id)
        return materials
    
    # copy all selected vertices
    def point_scan(self, point_ids, id):
        point_ids.append(id)
        return lwsdk.EDERR_NONE
    
    # copy all selected vertex positions
    def copy_vertices(self):
        positions = []
        self.point_ids = []
        self.point_index = {}
        # scan only selected points if any are selected
        nsel = self.op.pointCount(self.op.state, lwsdk.OPLYR_FG, lwsdk.EDCOUNT_SELECT)
        nall = self.op.pointCount(self.op.state, lwsdk.OPLYR_FG, lwsdk.EDCOUNT_ALL)
        result = self.op.fastPointScan(self.op.state, self.point_scan, (self.point_ids,), lwsdk.OPLYR_FG, nsel < nall)
        if result != lwsdk.EDERR_NONE:
            print('Point scan failed with error code: {}'.format(result))
            return positions
        for i, p_id in enumerate(self.point_ids):
            pos = self.op.pointPos(self.op.state, p_id)
            positions.append([pos[0], pos[1], pos[2]])
            self.point_index[str(p_id)] = i
        return positions
    
    # copy all surface type polygons
    def polygon_scan(self, polygon_ids, id):
        type = self.op.polyType(self.op.state, id)
        if type == lwsdk.LWPOLTYPE_FACE or type == lwsdk.LWPOLTYPE_SUBD or type == lwsdk.LWPOLTYPE_PTCH:
            polygon_ids.append(id)
        return lwsdk.EDERR_NONE

    # copy polygon vertex indices and attributes
    def copy_polygons(self):
        polygons = []
        self.polygon_ids = []
        nsel = self.op.polyCount(self.op.state, lwsdk.OPLYR_FG, lwsdk.EDCOUNT_SELECT)
        nall = self.op.polyCount(self.op.state, lwsdk.OPLYR_FG, lwsdk.EDCOUNT_ALL)
        # scan only selected polygons if any are selected
        result = self.op.fastPolyScan(self.op.state, self.polygon_scan, (self.polygon_ids,), lwsdk.OPLYR_FG, nsel < nall)
        if result != lwsdk.EDERR_NONE:
            print('Polygon scan failed with error code: {}'.format(result))
            return polygons
        for pol_id in self.polygon_ids:
            p_ids = self.op.polyPoints(self.op.state, pol_id)
            vertices = []
            for p_id in p_ids:
                vertices.append(self.index(p_id))
            surf_name = self.op.polySurface(self.op.state, pol_id)
            p_attrs = {
                'material_index': self.material_index.get(surf_name, 0)
            }
            polygons.append({
                'vertices': vertices,
                'attributes': p_attrs
            })
        return polygons

    # extract UV sets
    def extract_uv_sets(self):
        uv_sets = []
        for name in self.vmap_uv_ids:
            uv_set = {
                'name': name,
                'uvs': []
            }
            self.op.vMapSelect(self.op.state, name, lwsdk.LWVMAP_TXUV, 2)
            for i, pol_id in enumerate(self.polygon_ids):
                face_uvs = {
                    'index': i,
                    'values': []
                }
                p_ids = self.op.polyPoints(self.op.state, pol_id)
                for p_id in p_ids:
                    uv = self.op.pointVPGet(self.op.state, p_id, pol_id)[1]
                    if uv == None:
                        uv = self.op.pointVGet(self.op.state, p_id)[1]
                    if uv == None:
                        uv = [0.0, 0.0]
                    face_uvs['values'].append([uv[0], uv[1]])
                uv_set['uvs'].append(face_uvs)
            uv_sets.append(uv_set)
        if len(uv_sets) == 0:
            return None
        return uv_sets                 
    
    def new_layer(self):
        str = self.state_query.layerList(lwsdk.OPLYR_EMPTY, None)
        list = str.split(' ')
        print(str)
        if len(list) > 0:
            self.mod_command.evaluate(self.mod_command.data, "SETLAYER \"{}\"".format(list[0]))

    
    # Main paste function
    def paste(self, external_clipboard='tempfile', mod_command=None, new_mesh=False):
        if external_clipboard == 'tempfile':
            path = get_cpmf_tempfile_path()
            print('Pasting from: {}'.format(path))
            lwsdk.LWMessageFuncs().info('Pasting from: {}'.format(path), "")
            if not path:
                lwsdk.LWMessageFuncs().error('No file path specified for import', "")
                return False
            try:
                txt = read_tempfile(path)
            except Exception as e:
                lwsdk.LWMessageFuncs().error('Failed to read file: {}'.format(e), "")
                return False
        else:
            try:
                txt = clipboard_paste()
                lwsdk.LWMessageFuncs().info('Pasting from OS clipboard', "")
            except Exception as e:
                lwsdk.LWMessageFuncs().error('Failed to read clipboard: {}'.format(e), "")
                return False

        # parse
        try:
            self.data = json.loads(txt)
        except Exception as e:
            lwsdk.LWMessageFuncs().error('Invalid JSON: {}'.format(e), "")
            return False
        
        self.mod_command = mod_command
        self.surface_funcs = lwsdk.LWSurfaceFuncs()
        self.state_query = lwsdk.LWStateQueryFuncs()

        for obj_data in self.data.get('objects', []):
            mesh_data = obj_data.get('mesh', {})
            positions = mesh_data.get('positions', [])
            polygons = mesh_data.get('polygons', [])
            materials = mesh_data.get('materials', [])

            if new_mesh:
                self.new_layer()

            # setup the accessor
            self.op = mod_command.editBegin(0, 0, lwsdk.OPLYR_PRIMARY)
            if not self.op:
                lwsdk.LWMessageFuncs().error('Failed to engage mesh edit operations! {}'.format(sys.stderr), "")
                return False

            if positions:
                self.paste_vertices(positions)

            # paste materials data
            if materials:
                self.paste_materials(materials)

            # paste polygons data to geometry
            if polygons:
                self.paste_polygons(polygons, materials)

            self.op.done(self.op.state, lwsdk.EDERR_NONE, 0)

            # paste surface attribute data
            if materials:
                self.paste_surfaces(materials)

    # paste vertex positions
    def paste_vertices(self, positions):
        coord = self.data.get('metadata', {}).get('coordinate_system', '').lower()
        unit_scale = float(self.data.get('metadata', {}).get('unit_scale', 1.0))
        self.point_ids = []
        self.base_nvert = self.op.pointCount(self.op.state, lwsdk.OPLYR_FG, lwsdk.EDCOUNT_ALL)
        for p in positions:
            v = convert_vector_from_coord(p, coord)
            v *= unit_scale
            id = self.op.addPoint(self.op.state, [v.x, v.y, v.z])
            self.point_ids.append(id)

    # paste polygons
    def paste_polygons(self, polygons, materials):
        self.polygon_ids = []
        rev = True if self.data.get('metadata', {}).get('coordinate_system', '').lower().find('rh') >= 0 else False
        for poly in polygons:
            vert_indices = poly.get('vertices', [])
            face_verts = [self.point_ids[i] for i in vert_indices]
            if rev:
                face_verts.reverse()
            attributes = poly.get('attributes', {})
            surf = 'Default'
            if 'material_index' in attributes:
                material_index = int(attributes['material_index'])
                if material_index is not None and 0 <= material_index < len(materials):
                    surf = materials[material_index].get('name', '')
            id = self.op.addPoly(self.op.state, lwsdk.LWPOLTYPE_FACE, None, surf, face_verts)
            self.polygon_ids.append(id)
    
    # find surface by name
    def find_surafce_by_name(self, name):
        surface_id = self.surface_funcs.first()
        while surface_id:
            surf_name = self.surface_funcs.name(surface_id)
            if surf_name == name:
                return surface_id
            surface_id = self.surface_funcs.next(surface_id)
        return None

    # set the current surface
    def surf_SetSurf(self, surf_name, obj_name=None):
        cmd = "Surf_SetSurf \"{}\" \"{}\"".format(surf_name, obj_name)
        #print(cmd)
        return self.mod_command.evaluate(self.mod_command.data, cmd)
    
    # set the surface color
    def surf_SetColor(self, col):
        cmd = "Surf_SetColor {} {} {} {}".format(lwsdk.SURF_COLR, col[0], col[1], col[2])
        #print(cmd)
        return self.mod_command.evaluate(self.mod_command.data, cmd)

    # create missing surfaces from materials
    def paste_materials(self, materials):
        self.surfaces = []
        for i, material in enumerate(materials):
            name = material.get('name', '')
            surface_id = self.find_surafce_by_name(name)
            if surface_id:
                continue
            obj_name = self.state_query.object()
            surface_id = self.surface_funcs.create(obj_name, name)
            if surface_id:
                self.surfaces.append((surface_id, i))

    # set surface attributes from materials after meshEdit is done
    def paste_surfaces(self, materials):
        obj_name = self.state_query.object()
        for surface in self.surfaces:
            _, index = surface
            material = materials[index]
            name = material.get('name', '')
            col = material.get('base_color', ())
            self.surf_SetSurf(name, obj_name)
            self.surf_SetColor(col)