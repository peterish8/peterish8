"""Intel Open Image Denoise, through Blender's compositor, on any float picture with normals beside it."""
import bpy, numpy as np, os, tempfile


def _img(name, a):
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, float_buffer=True, alpha=False); im.colorspace_settings.name = 'Non-Color'
    q = np.ones((h, w, 4), np.float32); q[..., :3] = a[::-1]
    im.pixels.foreach_set(q.ravel()); im.update()
    p = os.path.join(tempfile.gettempdir(), f'{name}_{os.getpid()}.exr')
    im.filepath_raw = p; im.file_format = 'OPEN_EXR'; im.save()
    bpy.data.images.remove(im)
    im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'
    return im, p


def oidn(L, nrm, alb=None):
    h, w = L.shape[:2]
    sc = bpy.data.scenes.new('clean')
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'Raw'
    T = bpy.data.node_groups.new('clean', 'CompositorNodeTree'); sc.compositing_node_group = T
    T.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    dn = T.nodes.new('CompositorNodeDenoise'); out = T.nodes.new('NodeGroupOutput')
    tmp = []
    for k, a in (('Image', L), ('Normal', nrm), ('Albedo', alb)):
        if a is None:
            continue
        im, p = _img('oidn' + k, a.astype(np.float32)); tmp.append((im, p))
        n = T.nodes.new('CompositorNodeImage'); n.image = im
        T.links.new(n.outputs[0], dn.inputs[k])
    for i in dn.inputs:
        if i.name == 'Prefilter':
            i.default_value = 'None'
        if i.name == 'HDR':
            i.default_value = True
    T.links.new(dn.outputs[0], out.inputs[0])
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'
    p = os.path.join(tempfile.gettempdir(), f'oidn_out_{os.getpid()}.exr'); sc.render.filepath = p
    sc.render.use_compositing = True; sc.render.compositor_device = 'CPU'
    bpy.ops.render.render(write_still=True, scene=sc.name)
    im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'
    q = np.empty(im.size[0] * im.size[1] * im.channels, np.float32); im.pixels.foreach_get(q)
    q = q.reshape(im.size[1], im.size[0], -1)[::-1, :, :3].copy()
    bpy.data.images.remove(im); bpy.data.scenes.remove(sc); bpy.data.node_groups.remove(T); os.remove(p)
    for im, f in tmp:
        bpy.data.images.remove(im); os.remove(f)
    return q
