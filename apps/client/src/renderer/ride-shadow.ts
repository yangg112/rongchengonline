import * as THREE from 'three';

// Cast the animated rider and selected vehicle separately. Redrawing the
// entire district's cached sun map for each pedal stroke is much costlier.
export function rideShadow(player:THREE.Group,sun:THREE.Vector3) {
  const group=new THREE.Scene();
  group.add(player);
  const target=new THREE.WebGLRenderTarget(128,128,{depthBuffer:false});
  const floor=new THREE.Vector3();
  const mask=new THREE.ShaderMaterial({
    side:THREE.DoubleSide,depthTest:false,depthWrite:false,
    uniforms:{floorPoint:{value:floor},lightSlope:{value:new THREE.Vector2(sun.x/sun.y,sun.z/sun.y)}},
    vertexShader:`
      uniform vec3 floorPoint;
      uniform vec2 lightSlope;
      void main() {
        vec3 p=(modelMatrix*vec4(position,1.)).xyz-floorPoint;
        vec2 offset=p.xz-lightSlope*p.y;
        gl_Position=vec4(offset.x*.4,-offset.y*.4,0.,1.);
      }
    `,
    fragmentShader:'void main() { gl_FragColor=vec4(1.); }',
  });
  const shade=new THREE.ShaderMaterial({
    transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,
    uniforms:{silhouette:{value:target.texture},opacity:{value:0}},
    vertexShader:`
      varying vec2 texCoord;
      void main() {
        texCoord=uv;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }
    `,
    fragmentShader:`
      varying vec2 texCoord;
      uniform sampler2D silhouette;
      uniform float opacity;
      void main() {
        float alpha=0.;
        for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++) {
          alpha+=texture2D(silhouette,texCoord+vec2(float(x),float(y))*.0078).r;
        }
        gl_FragColor=vec4(.06,.095,.14,alpha*opacity/9.);
      }
    `,
  });
  const plane=new THREE.Mesh(new THREE.PlaneGeometry(5,5),shade);
  plane.rotation.x=-Math.PI/2;
  const clear=new THREE.Color();
  return {
    group,plane,
    draw(renderer:THREE.WebGLRenderer,camera:THREE.Camera,ground:number) {
      const lift=Math.max(0,player.position.y-ground);
      floor.set(player.position.x,ground,player.position.z);
      floor.x-=(.68+lift)*sun.x/sun.y;
      floor.z-=(.68+lift)*sun.z/sun.y;
      plane.position.copy(floor);
      plane.position.y+=.009;
      shade.uniforms.opacity!.value=.36/(1+lift*.72);
      const previous=renderer.getRenderTarget();
      const alpha=renderer.getClearAlpha();
      renderer.getClearColor(clear);
      group.overrideMaterial=mask;
      try {
        renderer.setClearColor(0,0);
        renderer.setRenderTarget(target);
        renderer.render(group,camera);
      } finally {
        renderer.setRenderTarget(previous);
        renderer.setClearColor(clear,alpha);
        group.overrideMaterial=null;
      }
    },
    dispose() {
      target.dispose();
      mask.dispose();
    }
  };
}
