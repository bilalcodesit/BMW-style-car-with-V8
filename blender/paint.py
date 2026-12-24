import bpy
from common import *
class N:
    def __init__(s,m): s.t=m.node_tree;s.n=s.t.nodes
    def new(s,t,**k):
        a=s.n.new(t)
        for q,v in k.items(): setattr(a,q,v)
        return a
    def link(s,a,b): s.t.links.new(a,b)
    def attr(s,name): return s.new('ShaderNodeAttribute',attribute_name=name).outputs['Fac']
    def lt(s,sock,v):
        a=s.new('ShaderNodeMath',operation='LESS_THAN');s.link(sock,a.inputs[0]);a.inputs[1].default_value=v;return a.outputs[0]
    def mix(s,fac,a,b):
        m=s.new('ShaderNodeMixShader');s.link(fac,m.inputs[0]);s.link(a,m.inputs[1]);s.link(b,m.inputs[2]);return m.outputs[0]
    def bsdf(s,col,rough,metal=0,coat=0,tex=None):
        b=s.new('ShaderNodeBsdfPrincipled');b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;b.inputs['Coat Weight'].default_value=coat;b.inputs['Coat Roughness'].default_value=.02
        if tex: s.link(tex,b.inputs['Base Color'])
        return b.outputs[0]
    def glass(s,tint,op):
        tr=s.new('ShaderNodeBsdfTransparent');tr.inputs[0].default_value=(*tint,1);gl=s.new('ShaderNodeBsdfGlossy');gl.inputs['Roughness'].default_value=.015
        fr=s.new('ShaderNodeFresnel');fr.inputs[0].default_value=1.55
        k=s.new('ShaderNodeMath',operation='MULTIPLY');s.link(fr.outputs[0],k.inputs[0]);k.inputs[1].default_value=.07
        return s.mix(k.outputs[0],tr.outputs[0],gl.outputs[0])
def start(name):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes.clear();return m,N(m)
def paint(wrap=None,color=(.85,.86,.88)):
    m,n=start('paint');out=n.new('ShaderNodeOutputMaterial');tex=None
    if wrap:
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(wrap);t.extension='EXTEND';u=n.new('ShaderNodeUVMap',uv_map='wrap');n.link(u.outputs[0],t.inputs[0]);tex=t.outputs[0]
    p=n.bsdf(color,.32,0,1,tex);blk=n.bsdf((.012,.012,.014),.32,0,.3);seam=n.bsdf((.004,.004,.004),.7)
    a=n.mix(n.lt(n.attr('seam'),.0062),p,seam);a=n.mix(n.lt(n.attr('trim'),0),a,blk);a=n.mix(n.lt(n.attr('cab'),0),a,seam)
    tr=n.new('ShaderNodeBsdfTransparent').outputs[0]
    a=n.mix(n.lt(n.attr('hole'),0),a,tr)
    a=n.mix(n.lt(n.attr('lens'),0),a,n.glass((.93,.95,1),.1))
    geo=n.new('ShaderNodeNewGeometry')
    a2=n.mix(geo.outputs['Backfacing'],a,n.mix(n.lt(n.attr('hole'),0),seam,tr))
    n.link(a2,out.inputs[0]);return m,tex
def cabinmat(wrap,color=(.85,.86,.88)):
    m,n=start('cabin');out=n.new('ShaderNodeOutputMaterial');tex=None
    if wrap:
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(wrap);t.extension='EXTEND';u=n.new('ShaderNodeUVMap',uv_map='wrap');n.link(u.outputs[0],t.inputs[0]);tex=t.outputs[0]
    p=n.bsdf(color,.32,0,1,tex);blk=n.bsdf((.008,.008,.01),.12,0,1)
    a=n.mix(n.lt(n.attr('glass'),.026),p,blk);a=n.mix(n.lt(n.attr('glass'),0),a,n.glass((.30,.33,.35),.1))
    geo=n.new('ShaderNodeNewGeometry');a=n.mix(geo.outputs['Backfacing'],a,n.mix(n.lt(n.attr('glass'),0),n.bsdf((.02,.02,.022),.8),n.glass((.75,.8,.82),.1)))
    n.link(a,out.inputs[0]);return m
