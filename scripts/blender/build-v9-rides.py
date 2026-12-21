"""Build the three additional metre-scale rides for the browser garage.

Run Blender in background mode with --python-exit-code 1 -P this_file.py.
Parts are authored in game axes (+Y up, +Z forward), with wheel, hand and
pedal pivots matching the original v9 rider. No external artwork is used.
"""
import hashlib
import json
from math import cos, pi, sin, tau
from pathlib import Path
import sys

import bpy
from io_scene_gltf2.io.exp import meshopt
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(ROOT / 'work/map-geometry'))
from PIL import Image
from vehicle_mesh import Shell, anchor

OUT = ROOT / 'outputs/v9-vehicles-r7'
MODELS = ROOT / 'apps/client/public/assets/models/v9'
OUT.mkdir(parents=True, exist_ok=True)
meshopt.EXP_FILTER_BITS = 24

TIRE, INK, ALLOY, PAINT, LIP, WHITE, HIDE, SADDLE, RED, LAMP, MIRROR, GOLD, BRASS, RIM, STRAP, SLATE = range(16)
LIVERY = {
    'gravel': ('aabfc4', 'dce7e6', 'd47635'),
    'cargo': ('195447', '38836a', 'd0a574'),
    'touring': ('78263b', 'ae4050', 'deb46d'),
}


def materials(name):
    """One UV atlas per vehicle. Green = roughness, blue = metallic."""
    paint, lip, gold = LIVERY[name]
    colors = ['242934', '303b43', 'bdcbd1', paint, lip, 'f2e7ce', '57332a', '874932',
              'd53931', 'ffe9af', '94b9c7', gold, 'b98a47', '44535c', 'a56b40', '607783']
    roughness = [.88, .62, .29, .34, .31, .47, .77, .56, .27, .25, .19, .45, .42, .45, .62, .46]
    metallic = [0, .26, .73, .28, .30, .04, 0, 0, .06, .04, .45, .22, .50, .60, 0, .5]
    color, orm = (Image.new('RGB', (256,256)) for _ in range(2))
    for slot, swatch in enumerate(colors):
        rgb = bytes.fromhex(swatch)
        grain = 1 if slot in (TIRE, HIDE, SADDLE, STRAP) else .32
        for v in range(64):
            for u in range(64):
                # Soft baked occlusion at seams and a fine directional grain.
                grain_value = (sin(v*6.08+cos((u%12)*1.5)) + cos((u%12)*8.91+sin(v*2.3)))*grain
                light = .88+.12*sin(pi*v/64)+.032*grain_value
                if slot in (LAMP, RED, MIRROR):
                    light += .06*sin(1.9*u)+.05*cos(v*.73)
                at = (64*(slot%4)+u,64*(slot//4)+v)
                color.putpixel(at,tuple(min(255,round(c*light)) for c in rgb))
                orm.putpixel(at,(255,round(255*roughness[slot]+grain_value*9),round(255*metallic[slot])))
    material = bpy.data.materials.new(name+' • enamel / alloy / leather')
    tree = material.node_tree
    bsdf = tree.nodes.get('Principled BSDF')
    for suffix, image in [('color',color), ('orm',orm)]:
        path = OUT / (name+'-'+suffix+'.png')
        image.save(path,optimize=True)
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(path))
        tex.image.pack()
        if suffix == 'color':
            tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
        else:
            tex.image.colorspace_settings.name='Non-Color'
            channels=tree.nodes.new('ShaderNodeSeparateColor')
            tree.links.new(tex.outputs['Color'],channels.inputs['Color'])
            tree.links.new(channels.outputs['Green'],bsdf.inputs['Roughness'])
            tree.links.new(channels.outputs['Blue'],bsdf.inputs['Metallic'])
    return material


class Part(Shell):
    def skin(self, color, rings, cap=True, emblem=False):
        start = len(self.uv)
        super().skin(color,rings,cap,emblem)
        n = len(rings[0])
        def uv(u,v):
            return ((color%4+.08+.84*u)*.25,1-(color//4+.92-.84*v)*.25)
        # Map each sweep continuously rather than sampling a single flat column.
        self.uv[start:] = [uv(s/n,t/(len(rings)-1))
            for j in range(len(rings)-1) for k in range(n)
            for s,t in [(k,j),(k+1,j),(k+1,j+1),(k,j+1)]]
        if cap:
            self.uv.extend(uv(.5+.46*sin(k*tau/n),.5+.46*cos(k*tau/n))
                           for k in [*reversed(range(n)), *range(n)])

    def path(self,color,points,radius,n=6):
        """Continuous bent pipe with a transported cross-section."""
        p = list(map(Vector,points))
        rings=[]
        normal = (p[1]-p[0]).orthogonal().normalized()
        for i,centre in enumerate(p):
            axis = (p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
            normal = (normal-axis*normal.dot(axis)).normalized()
            other = axis.cross(normal)
            rings.append([centre+radius*(normal*cos(tau*k/n)+other*sin(tau*k/n)) for k in range(n)])
        self.skin(color,rings)

    def arch(self,color,axle,radius,outer,width,begin,end):
        self.skin(color,[[(x,radius+r*sin(a),axle+r*cos(a)) for x,r in
            [(-width,outer-.017),(-width*.8,outer),(width*.8,outer),(width,outer-.017),
             (width*.72,outer-.008),(-width*.72,outer-.008)]]
            for a in [begin+(end-begin)*k/16 for k in range(17)]])

    def wicker(self,slot,h,w,d):
        section=[]
        for i in range(16):
            s,c=sin(i*tau/16),cos(i*tau/16)
            section.append((w*abs(s)**.45*(-1 if s<0 else 1),.543+d*abs(c)**.45*(-1 if c<0 else 1)))
        self.skin(slot,[[(x,y,z) for x,z in section] for y in [h-.011,h+.011]],False)

    def pannier(self, color, x, z, y, w, d, h):
        self.fairing(color,[(y,z,w*.77,d*.85,x),(y+.02,z,w,d,x),
                            (y+h-.035,z,w,d,x),(y+h-.03,z,w*.95,d*.96,x)],12,.36)
        self.fairing(INK,[(y+h-.033,z,w,d,x),(y+h-.021,z,w,d,x)],12,.36)
        self.fairing(SADDLE if color==HIDE else color,
                     [(y+h-.022,z,w*1.03,d*1.02,x),(y+h,z,w*.92,d*.93,x)],12,.36)


def wheel(mat, name, z, kind):
    motor = kind=='touring'
    radius = .235 if motor else .326
    wheel = Part(mat,name,(0,radius,z))
    def lathe(slot,profile,n=32):
        wheel.skin(slot,[[(x,radius+r*sin(k*tau/n),z+r*cos(k*tau/n)) for k in range(n)]
                         for x,r in reversed(profile)],False)
    w = .062 if motor else (.026 if kind=='cargo' else .019)
    inner = .155 if motor else (.282 if kind=='cargo' else .295)
    rim = inner - (.017 if motor else (.014 if kind=='cargo' else .031))
    lathe(TIRE,[(-w*.71,inner),(-w,(inner+radius)*.5),(-w*.66,radius-.005),
                (0,radius),(w*.66,radius-.005),(w,(inner+radius)*.5),(w*.71,inner)])
    lathe(RIM if kind!='cargo' else ALLOY,
          [(w*.8,inner+.005),(w*.78,rim),(-w*.78,rim),(-w*.8,inner+.005)])
    for s in (-1,1):
        x= s*w
        if not motor:
            lathe(GOLD if kind=='gravel' else WHITE,[(x*1.015,inner+.004),(x*1.02,inner+.014)][::s])
        else:
            lathe(GOLD,[(x*.81,inner-.006),(x*.812,inner-.002)][::s])
    count = 6 if motor else 16
    for i in range(count):
        a = i*tau/count
        shift = .29 if motor else (.65 if i%2 else -.65)
        start_r=.038 if motor else .017
        wheel.tube(SLATE if motor else ALLOY, ((.023 if i%2 else -.023) if not motor else 0,
                   radius+start_r*sin(a+shift),z+start_r*cos(a+shift)),
                   (0,radius+rim*sin(a),z+rim*cos(a)),.017 if motor else .0025,5 if motor else 3)
    axis = .086 if motor else .048
    wheel.tube(INK,(-axis,radius,z),(axis,radius,z),.043 if motor else .019,10)
    for s in (-1,1):
        wheel.tube(ALLOY,(s*axis,radius,z),(s*(axis+.006),radius,z),.017 if motor else .009,6)
    if kind!='cargo':
        disc=.107 if motor else .077
        x = -.055 if motor else -.029
        lathe(ALLOY,[(x,disc),(x+.004,disc),(x+.004,disc*.76),(x,disc*.76),(x,disc)],20)
        for i in range(5):
            a=i*tau/5
            wheel.tube(SLATE,(x,radius,z),(x,radius+disc*.8*sin(a),z+disc*.8*cos(a)),.006,4)
    return wheel.emit()


def bicycle(mat,kind):
    cargo=kind=='cargo'
    bottom=(0,.395,-.087)
    top=(0,.659,-.204)
    head=(0,.694,.364)
    body=Part(mat,'frame')
    body.tube(PAINT,bottom,top,.023,9)
    body.tube(PAINT,(0,.623,.389),head,.03,10)
    if cargo:
        body.path(PAINT,[bottom,(0,.388,.044),(0,.409,.129),(0,.485,.233),head],.029,9)
        body.path(LIP,[(0,.502,-.131),(0,.485,.035),(0,.503,.164),(0,.58,.279),head],.014)
        body.arch(PAINT,-.55,.326,.354,.04,.5,2.71)
        body.arch(PAINT,.55,.326,.354,.04,1.05,2.76)
        body.fairing(PAINT,[(.318,-.288,.019,.25,.046),(.436,-.288,.019,.267,.046)],8,.4)
    else:
        body.tube(PAINT,bottom,(0,.633,.38),.026,10)
        body.tube(PAINT,top,head,.018,9)
        body.tube(LIP,(0,.575,.268),(0,.623,.365),.027,10)
        body.tube(GOLD,(0,.653,-.205),(0,.657,-.205),.025,10)
        body.tube(INK,(0,.44,-.108),(0,.466,-.118),.025,8)
        # Frame bottle and its cap, on the inside of the down tube.
        body.tube(SLATE,(0,.447,-.053),(0,.575,.188),.031,9)
        body.tube(GOLD,(0,.575,.188),(0,.589,.214),.026,9)
        body.tube(INK,(0,.589,.214),(0,.595,.225),.013,8)
        body.tube(INK,(0,.678,.293),(0,.676,.258),.02,8)
        for z in (.203,.246):
            body.tube(GOLD,(0,.683,z),(0,.683,z+.017),.019,9)
        # Alloy bottle cage, on the frame rather than the rotating crank.
        for s in (-1,1):
            body.path(INK,[(s*.015,.423,-.021),(s*.032,.49,.035),
                      (s*.029,.536,.078),(s*.011,.549,.073)],.003,4)
    body.tube(INK if not cargo else ALLOY,top,(0,.765,-.239),.017,9)
    body.fairing(HIDE if cargo else TIRE,[(.756,-.24,.047,.08),(.772,-.245,.073,.113),
                                         (.794,-.239,.066,.10)],12,.7)
    body.tube(RIM,(-.071,.395,-.087),(.071,.395,-.087),.022,10)
    body.tube(INK,(.042,.395,-.087),(.054,.395,-.087),.071,16)
    body.tube(ALLOY,(.054,.395,-.087),(.058,.395,-.087),.054,14)
    body.tube(SLATE,(.031,.326,-.55),(.047,.326,-.55),.034,12)
    for sign in (-1,1):
        body.tube(PAINT,(sign*.041,.326,-.55),(sign*.018,.626,-.191),.011)
        body.tube(PAINT,(sign*.041,.326,-.55),(sign*.029,.395,-.087),.014)
        body.tube(INK,(.044,.395+sign*.068,-.087),(.044,.326+sign*.031,-.55),.005,4)
        # The stem rotates about the hand pivot. Keep the two axle ends at
        # the wheel hub even at full steering lock.
        body.path(PAINT if cargo else INK,[(sign*.046,.326,.55),(sign*.049,.405,.491),
                  (sign*.047,.642,.381),(0,.669,.37)],.016,8)
        body.tube(LIP,(sign*.048,.503,.452),(sign*.047,.542,.429),.018,8)
        body.path(ALLOY,[(sign*.015,.741,-.234),(sign*.031,.763,-.294),
                  (sign*.032,.771,-.161)],.004,4)
    if cargo:
        # Rear rack carries a pair of leather roller panniers, with two closures each.
        body.fairing(SADDLE,[(.689,-.568,.092,.19),(.704,-.568,.094,.193)],8,.32)
        for offset in (-.057,0,.057):
            body.tube(STRAP,(offset,.705,-.412),(offset,.705,-.722),.003,4)
        for s in (-1,1):
            x=s*.125
            body.path(ALLOY,[(s*.06,.693,-.738),(s*.056,.33,-.55),(s*.06,.693,-.417)],.008)
            body.path(RIM,[(s*.059,.693,-.642),(s*.118,.678,-.642),(s*.118,.626,-.61)],.008)
            body.tube(ALLOY,(s*.042,.326,-.55),(s*.039,.487,-.856),.004,4)
            body.tube(ALLOY,(s*.044,.326,.55),(s*.035,.454,.232),.004,4)
            body.pannier(HIDE,x,-.574,.413,.071,.138,.26)
            for z in (-.65,-.498):
                body.path(STRAP,[(s*.1,.677,z),(s*.193,.677,z),(s*.202,.655,z),(s*.202,.487,z)],.011,4)
                body.fairing(BRASS,[(.547,z,.005,.017,s*.211),(.57,z,.005,.017,s*.211)],6,.28)
            body.tube(WHITE,(s*.088,.575,-.712),(s*.166,.575,-.712),.011,5)
        body.tube(RED,(0,.675,-.734),(0,.675,-.774),.023,10)
    else:
        # Compact roll under the saddle. Short sleeves expose the carbon seat post.
        body.fairing(INK,[(.668,-.314,.029,.045),(.74,-.316,.042,.058),(.761,-.316,.032,.048)],8,.4)
        body.tube(RED,(0,.717,-.371),(0,.717,-.385),.017,9)
        body.path(INK,[(-.028,.795,.327),(-.054,.724,.337),(-.038,.593,.405),
                  (-.05,.404,.484)],.003,5)
        for z in (-.55,.55):
            body.fairing(INK,[(.365,z-.036,.012,.023,-.042),(.391,z-.047,.019,.026,-.042),
                         (.406,z-.052,.013,.022,-.042)],8,.55)
    triangles=body.emit()

    bars=Part(mat,'steering',(0,.892,.285))
    bars.tube(INK if not cargo else ALLOY,head,(0,.856,.306),.016,9)
    bars.tube(INK,(0,.836,.313),(0,.889,.228),.018,8)
    for s,side in [(-1,'left'),(1,'right')]:
        bars.path(ALLOY if cargo else TIRE,[(0,.889,.228),(s*.121,.892,.228),
                  (s*.162,.892,.19),(s*.209,.892,.19)],.012)
        bars.tube(SADDLE if cargo else INK,(s*.147,.892,.19),(s*(.245 if cargo else .231),.892,.19),.018,8)
        if not cargo:
            # The rider grips the tops. The wrapped drops curl back below them.
            bars.path(TIRE,[(s*.225,.892,.19),(s*.228,.885,.239),(s*.228,.861,.263),
                      (s*.228,.824,.275),(s*.228,.789,.261),(s*.228,.77,.23),
                      (s*.228,.762,.145)],.017,8)
            bars.tube(GOLD,(s*.228,.763,.153),(s*.228,.762,.142),.0177,8)
            bars.path(ALLOY,[(s*.225,.871,.262),(s*.225,.846,.294),(s*.225,.802,.293)],.007,5)
            bars.path(INK,[(s*.217,.868,.253),(s*.132,.758,.334),(s*.046,.736,.337),
                      (s*.009,.748,.347)],.003,4)
        else:
            bars.tube(ALLOY,(s*.162,.884,.204),(s*.238,.863,.225),.006,5)
        anchor(side+'Grip',(s*.194,0,-.095),bars.node)
    if cargo:
        # Tapered wicker basket with metal subframe and an open interior.
        for s in (-1,1):
            bars.path(RIM,[(0,.736,.355),(s*.105,.703,.423),(s*.105,.704,.6)],.009)
        bars.fairing(STRAP,[(.703,.543,.142,.105),(.713,.543,.146,.112)],12,.38)
        for y in (.727,.762,.797,.832,.867,.889):
            factor=(y-.72)/.18
            w,d=.144+.033*factor,.11+.032*factor
            bars.wicker(GOLD,y,w,d)
        for s in (-1,1):
            for t in [-1,0,1]:
                bars.tube(STRAP,(s*.142,.712,.543+t*.074),(s*.176,.897,.543+t*.096),.007,4)
                bars.tube(STRAP,(t*.091,.712,.543+s*.108),(t*.112,.897,.543+s*.14),.007,4)
        bars.tube(INK,(0,.797,.661),(0,.797,.717),.04,12)
        bars.tube(LAMP,(0,.797,.716),(0,.797,.724),.031,12)
    else:
        bars.tube(INK,(0,.813,.319),(0,.813,.385),.023,9)
        bars.tube(LAMP,(0,.813,.384),(0,.813,.39),.018,9)
    triangles+=bars.emit()
    crank=Part(mat,'crank',bottom)
    for s,side in [(-1,'left'),(1,'right')]:
        x,y,z=s*.102,bottom[1]+s*.105,bottom[2]
        crank.tube(ALLOY,(s*.067,bottom[1],z),(s*.067,y,z),.012,7)
        crank.tube(INK,(s*.067,y,z),(x,y,z),.007,6)
        pedal=Part(mat,side+'Pedal',(x,y,z))
        pedal.node.parent=crank.node
        pedal.node.location-=crank.node.location
        pedal.fairing(INK,[(y-.007,z,.04,.028),(y+.008,z,.042,.028)],8,.35)
        triangles+=pedal.emit()
    return triangles+crank.emit()


def touring(mat):
    body=Part(mat,'frame')
    # The step-through opening stays clear for the courier's lower legs.
    body.fairing(INK,[(.178,.032,.109,.325),(.225,.032,.182,.37),(.268,.032,.18,.37)])
    body.fairing(TIRE,[(.268,.048,.18,.352),(.284,.048,.175,.351)])
    body.fairing(PAINT,[(.203,-.293,.13,.165),(.355,-.347,.174,.261),
                        (.497,-.434,.179,.323),(.554,-.386,.132,.28)])
    body.fairing(INK,[(.525,-.243,.144,.208),(.567,-.252,.152,.225),(.62,-.251,.143,.191)])
    body.fairing(HIDE,[(.543,-.575,.127,.141),(.624,-.575,.142,.159),(.655,-.58,.127,.118)])
    body.fairing(PAINT,[(.219,.338,.127,.073),(.349,.402,.178,.095),(.481,.438,.192,.084),
                        (.622,.465,.211,.141),(.716,.485,.209,.168),(.795,.447,.164,.107)])
    body.fairing(INK,[(.54,.491,.13,.078),(.626,.55,.155,.085),(.706,.56,.127,.111)],12,.54)
    body.fairing(LIP,[(.696,.512,.188,.162),(.746,.47,.188,.153),(.784,.447,.135,.102)])
    body.fairing(SLATE,[(.717,.395,.145,.091),(.803,.388,.148,.09),(.819,.388,.142,.086)])
    body.arch(PAINT,.665,.235,.257,.076,.94,2.68)
    body.arch(TIRE,-.665,.235,.267,.078,.64,2.47)
    body.tube(INK,(0,.545,-.746),(0,.545,-.805),.07,10)
    body.tube(RED,(-.085,.558,-.807),(.085,.558,-.807),.03,8)
    body.tube(ALLOY,(-.089,.528,-.811),(.089,.528,-.811),.007,6)
    body.fairing(INK,[(.318,-.86,.074,.009),(.465,-.818,.088,.013)],8,.28)
    body.fairing(RED,[(.358,-.865,.06,.009),(.38,-.859,.059,.011)],8,.35)
    body.tube(SLATE,(-.11,.642,-.762),(.11,.642,-.762),.009)
    for s in (-1,1):
        x=s*.2
        for z in [-.09,-.035,.02,.075,.13,.185]:
            body.tube(RIM,(s*.047,.284,z),(s*.147,.284,z),.004,4)
        body.path(INK,[(s*.129,.513,-.44),(s*.138,.496,-.622),(s*.14,.415,-.672)],.017)
        body.path(ALLOY,[(s*.108,.762,.503),(s*.116,.855,.482),(s*.103,.906,.461)],.007)
        body.tube(INK,(s*.092,.235,-.665),(s*.092,.288,-.338),.038)
        body.tube(ALLOY,(s*.112,.246,-.604),(s*.112,.481,-.468),.02)
        body.path(ALLOY,[(s*.128,.593,-.518),(s*.128,.64,-.545),
                  (s*.128,.644,-.766),(s*.111,.614,-.808)],.011)
        body.tube(ALLOY,(s*.092,.235,.665),(s*.092,.56,.474),.019)
        body.tube(RIM,(s*.092,.235,.665),(s*.092,.382,.581),.027)
        body.tube(INK,(s*.161,.217,-.309),(s*.161,.217,.318),.024,7)
        body.tube(GOLD,(s*.18,.221,-.271),(s*.18,.221,.265),.006,5)
        body.path(LIP,[(s*.177,.433,-.418),(s*.156,.38,-.183),(s*.135,.254,-.125)],.019)
        body.path(GOLD,[(s*.163,.655,.575),(s*.21,.64,.485),(s*.182,.596,.384)],.007)
        body.path(LAMP,[(s*.028,.683,.669),(s*.098,.69,.649),(s*.162,.692,.614)],.015,7)
        body.tube(LAMP,(s*.078,.645,.626),(s*.078,.645,.654),.029,10)
        body.tube(GOLD,(s*.165,.658,.593),(s*.19,.658,.602),.014)
        body.pannier(PAINT,x,-.626,.29,.086,.202,.262)
        body.path(GOLD,[(s*.142,.489,-.824),(s*.262,.489,-.825),
                  (s*.288,.489,-.759),(s*.288,.489,-.493)],.006)
        body.tube(RED,(s*.16,.448,-.826),(s*.239,.448,-.826),.011)
        body.tube(GOLD,(s*.113,.499,-.812),(s*.15,.499,-.812),.013)
        body.tube(INK,(s*.285,.413,-.691),(s*.285,.413,-.518),.01,5)
    triangles=body.emit()
    # A gently bowed acrylic screen and its pair of brushed support struts.
    glass=bpy.data.materials.new('Smoked windscreen')
    shader=glass.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.12,.25,.285,1)
    shader.inputs['Roughness'].default_value=.17
    shader.inputs['Alpha'].default_value=.54
    glass.surface_render_method='BLENDED'
    glass.use_backface_culling=False
    screen=Part(glass,'screen')
    screen.fairing(MIRROR,[(.751,.541,.133,.026),(.88,.481,.175,.021),(.981,.431,.145,.013),
                          (.998,.42,.115,.009)],12,.58)
    triangles+=screen.emit()
    bars=Part(mat,'steering',(0,.842,.331))
    bars.tube(ALLOY,(0,.773,.389),(0,.842,.331),.032,8)
    bars.fairing(INK,[(.805,.33,.087,.068),(.851,.33,.106,.064),(.867,.33,.088,.056)],8)
    bars.fairing(MIRROR,[(.867,.324,.077,.047),(.873,.324,.074,.045)],8)
    for s,side in [(-1,'left'),(1,'right')]:
        bars.path(RIM,[(0,.841,.33),(s*.122,.846,.264),(s*.185,.842,.182)],.019)
        bars.tube(TIRE,(s*.164,.842,.182),(s*.29,.842,.182),.022,8)
        bars.tube(ALLOY,(s*.168,.826,.212),(s*.283,.813,.233),.007,5)
        bars.path(ALLOY,[(s*.148,.845,.239),(s*.202,.928,.271),(s*.255,.954,.276)],.009)
        bars.tube(INK,(s*.265,.954,.276),(s*.265,.954,.307),.046,8)
        bars.tube(MIRROR,(s*.265,.954,.269),(s*.265,.954,.278),.038,8)
        anchor(side+'Grip',(s*.225,0,-.149),bars.node)
    return triangles+bars.emit()


def build(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=materials(kind)
    motor=kind=='touring'
    axle=.665 if motor else .55
    triangles=wheel(mat,'rearWheel',-axle,kind)+wheel(mat,'frontWheel',axle,kind)
    triangles+=touring(mat) if motor else bicycle(mat,kind)
    bpy.context.view_layer.update()
    points=[obj.matrix_world @ v.co for obj in bpy.context.scene.objects if obj.type=='MESH' for v in obj.data.vertices]
    size=[max(p[i] for p in points)-min(p[i] for p in points) for i in (0,2,1)]
    expected=[.622,1.,1.8] if motor else [.49,.91,1.752]
    print('Before export:',kind,triangles,size,flush=True)
    assert max(abs(a-b) for a,b in zip(size,expected))<.003
    assert abs(min(p.z for p in points))<.0001
    assert triangles<8000
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(kind+'.blend')),compress=True)
    path=MODELS/(kind+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_animations=False,
                              export_meshopt_compression_enable=True,export_meshopt_extension='EXT_meshopt_compression',
                              export_copyright='RongchengOnline original '+kind)
    data=path.read_bytes()
    gltf=json.loads(data[20:20+int.from_bytes(data[12:16],'little')])
    assert 'EXT_meshopt_compression' in gltf['extensionsUsed']
    assert all('bufferView' in image for image in gltf['images'])
    assert 'metallicRoughnessTexture' in gltf['materials'][0]['pbrMetallicRoughness']
    nodes={n['name']:n for n in gltf['nodes']}
    assert {'frontWheel','rearWheel','steering','leftGrip','rightGrip'}<=nodes.keys()
    assert motor or {'crank','leftPedal','rightPedal'}<=nodes.keys()
    actual_tris=sum(gltf['accessors'][p['indices']]['count']//3 for mesh in gltf['meshes'] for p in mesh['primitives'])
    assert actual_tris==triangles
    anchors={k:[round(t,5) for t in v.get('translation',[0,0,0])] for k,v in nodes.items() if 'mesh' not in v}
    return dict(triangles=triangles,size=size,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                anchors=anchors, meshes=len(gltf['meshes']), images=len(gltf['images']))


audit={kind:build(kind) for kind in LIVERY}
(OUT/'audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
print(audit)
