import { HOPELESS, nextScale } from './world';

/**
 * Brings one film-quality picture to life: depth moves the view, fires flicker, smoke drifts,
 * embers rise and a searchlight sweeps. The picture is drawn once in a 3D studio program, which
 * an ordinary laptop could not do live.
 *
 * Nothing here may flash: every change of light is small, and slower than twice a second.
 * Measured for each picture: no point changes from dark to light and back three times in a second.
 */

const VERTEX = 'attribute vec2 p;varying vec2 v;void main(){v=p*.5+.5;gl_Position=vec4(p,0.,1.);}';

const FRAGMENT = `precision highp float;
varying vec2 v;
uniform sampler2D picture, depth;
uniform vec2 screen, shape, focus;
uniform float time, embers, beam, smoke;

float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){
  vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
float cloud(vec2 p){return noise(p)*.55+noise(p*2.1+7.)*.3+noise(p*4.3+3.)*.15;}

/* Glowing ash in one layer. Each square of the grid holds one, rising and drifting. */
float ash(vec2 p,float size,float speed,float seed){
  p.y-=time*speed;p.x+=sin(time*.35+p.y*2.+seed)*.12;
  vec2 cell=floor(p),at=fract(p);
  float r=hash(cell+seed);
  if(r<.62)return 0.;
  vec2 home=vec2(.2+.6*hash(cell+seed+1.),.2+.6*hash(cell+seed+2.));
  float glow=.65+.35*sin(time*(1.+2.*hash(cell+seed+3.))+r*40.);
  return smoothstep(size,size*.2,length((at-home)*vec2(1.,.72)))*glow;
}

void main(){
  /* Fill the screen, whatever its shape, keeping the important part in view. */
  float wide=screen.x/screen.y,own=shape.x/shape.y;
  vec2 part=wide>own?vec2(1.,own/wide):vec2(wide/own,1.);
  part*=.965;
  vec2 uv=clamp(focus,part*.5,1.-part*.5)+(v-.5)*part;

  /* The camera breathes. What is near moves more than what is far. */
  vec2 sway=vec2(sin(time*.21),cos(time*.17)*.45)*.0085;
  float near=texture2D(depth,uv).r;
  near=texture2D(depth,uv+sway*(near-.45)).r;
  vec2 at=uv+sway*(near-.45);
  vec3 c=texture2D(picture,at).rgb;

  /* Firelight. Only warm, bright places change, each fire in its own time. */
  float warm=smoothstep(.10,.45,c.r-c.b)*smoothstep(.22,.75,c.r);
  float lick=noise(vec2(at.x*5.,time*1.5))-.5;
  vec2 heat=vec2(noise(at*vec2(38.,26.)-vec2(0.,time*1.1))-.5,0.)*.004*warm*step(near,.75);
  c=mix(c,texture2D(picture,at+heat).rgb,warm);
  c*=1.+warm*lick*.32;

  /* Smoke in the distance. */
  float far=1.-smoothstep(.05,.6,near);
  float s=cloud(vec2(at.x*3.2-time*.022,at.y*2.3-time*.012)+cloud(at*2.+time*.01));
  c=mix(c,mix(c,vec3(.24,.27,.32),.5),far*smoothstep(.42,.85,s)*smoke);

  /* One slow searchlight behind everything near. */
  vec2 from=vec2(.16,.30),ray=(at-from)*vec2(own,1.);
  float turn=.95+.42*sin(time*.13),angle=atan(ray.y,ray.x)-turn;
  float cone=smoothstep(.085,.0,abs(angle))*smoothstep(1.25,.05,length(ray));
  c+=vec3(.55,.68,.85)*cone*(1.-smoothstep(.03,.16,near))*beam*(.55+.45*s);

  vec2 g=vec2(v.x*wide,v.y);
  float a=ash(g*7.,.030,.16,1.)*.5+ash(g*4.2,.026,.13,9.)*.8+ash(g*2.3,.016,.11,21.);
  c+=vec3(1.,.47,.13)*a*embers;
  gl_FragColor=vec4(c,1.);
}`;

type Look = { focus: [number, number]; embers: number; beam: number; smoke: number };

export type Scene = { run: (moving: boolean) => void; stop: () => void };

export async function startScene(
  canvas: HTMLCanvasElement,
  sources: { picture: string; depth: string },
  look: Look,
  tooSlow: () => void,
): Promise<Scene | undefined> {
  const gl = canvas.getContext('webgl', {
    ...{ alpha: false, antialias: false, depth: false },
    // Without a graphics chip the processor would draw all this, and the work would crawl.
    failIfMajorPerformanceCaveat: true,
  });
  if (!gl || drawnByProcessor(gl)) return undefined;
  const [picture, depth] = await Promise.all([load(sources.picture), load(sources.depth)]);
  const program = build(gl);
  if (!program) return undefined;
  // biome-ignore lint/correctness/useHookAtTopLevel: this belongs to the graphics chip, not to React.
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const at = (name: string) => gl.getUniformLocation(program, name);
  [picture, depth].forEach((image, i) => {
    gl.activeTexture(gl.TEXTURE0 + i);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
    for (const edge of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) {
      gl.texParameteri(gl.TEXTURE_2D, edge, gl.CLAMP_TO_EDGE);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.uniform1i(at(i ? 'depth' : 'picture'), i);
  });
  gl.uniform2f(at('shape'), picture.naturalWidth, picture.naturalHeight);
  gl.uniform2f(at('focus'), ...look.focus);
  gl.uniform1f(at('embers'), look.embers);
  gl.uniform1f(at('beam'), look.beam);
  gl.uniform1f(at('smoke'), look.smoke);
  const [size, clock] = [at('screen'), at('time')];

  let scale = Math.min(1, 1600 / Math.max(1, canvas.clientWidth));
  let frame = 0;
  let time = 0;
  let last = 0;
  let slow = 0;
  let counted = 0;
  const draw = (now: number) => {
    frame = requestAnimationFrame(draw);
    const passed = now - last;
    if (passed < 30) return; // Thirty pictures a second are enough, and spare the battery.
    last = now;
    time += Math.min(passed, 100) / 1000;
    slow += passed;
    counted++;
    if (counted === 45 || (counted >= 6 && slow / counted > HOPELESS)) {
      const next = nextScale(scale, slow / counted);
      if (!next) {
        stop();
        return tooSlow();
      }
      scale = next;
      slow = counted = 0;
    }
    const [w, h] = [canvas.clientWidth, canvas.clientHeight].map((n) => Math.round(n * scale));
    if (!w || !h) return;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
      gl.viewport(0, 0, w, h);
      gl.uniform2f(size, w, h);
    }
    gl.uniform1f(clock, time);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const run = (moving: boolean) => {
    cancelAnimationFrame(frame);
    if (!moving) return;
    last = performance.now();
    slow = counted = 0; // A pause is not a slow frame.
    frame = requestAnimationFrame(draw);
  };
  const stop = () => {
    run(false);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
  };
  return { run, stop };
}

/** Some browsers say that they have a graphics chip when the processor does its work. */
function drawnByProcessor(gl: WebGLRenderingContext): boolean {
  const about = gl.getExtension('WEBGL_debug_renderer_info');
  const name = about ? String(gl.getParameter(about.UNMASKED_RENDERER_WEBGL)) : '';
  return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name);
}

async function load(source: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = source;
  await image.decode();
  return image;
}

function build(gl: WebGLRenderingContext): WebGLProgram | undefined {
  const program = gl.createProgram();
  for (const [kind, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, FRAGMENT],
  ] as const) {
    const shader = gl.createShader(kind);
    if (!shader) return undefined;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.bindAttribLocation(program, 0, 'p');
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) ? program : undefined;
}
