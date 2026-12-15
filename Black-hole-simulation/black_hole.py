"""Ray-traced black hole.
pip install moderngl pygame numpy imageio imageio-ffmpeg
python black_hole.py            # live window
python black_hole.py --export   # writes black_hole.mp4
Keys: SPACE pause, A ascii/smooth, arrows tilt/zoom, T auto tour, ESC quit
"""
import sys
import numpy as np
import moderngl

W, H, DURATION, FPS = 1280, 720, 44.5, 30

VERT = """#version 330
in vec2 p; out vec2 uv;
void main(){ uv=p*.5+.5; gl_Position=vec4(p,0,1); }"""

SCENE = """#version 330
in vec2 uv; out vec4 o;
uniform float t, inc, dist, roll;

float hash(vec3 p){ return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453); }
float noise(vec3 p){
  vec3 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  float a=mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x), mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x), f.y);
  float b=mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x), mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x), f.y);
  return mix(a,b,f.z);
}
vec4 disk(vec3 p, vec3 ray){
  float r=length(p.xz);
  if(r<2.6||r>12.) return vec4(0);
  float a=atan(p.z,p.x) - t*2.5/pow(r,1.5);        // Keplerian shear
  vec3 q=vec3(cos(a)*1.5, sin(a)*1.5, r*4.);        // stretched into streaks
  float n=.6*noise(q)+.3*noise(q*vec3(2,2,3))+.1*noise(q*vec3(4,4,8));
  float streak=smoothstep(.25,.8,n);
  vec3 vel=normalize(vec3(-p.z,0,p.x));
  float beta=sqrt(.5/max(r-1.,.5));
  float g=sqrt(1.-beta*beta)/(1.+beta*dot(vel,ray)); // Doppler factor
  float heat=clamp((r-2.6)/7.,0.,1.);
  vec3 c=mix(vec3(1.,.85,.62), vec3(.75,.28,.07), sqrt(heat));
  c=mix(c, vec3(.45,.7,1.), clamp((g-1.)*1.8,0.,.85)); // blueshift side
  float fade=smoothstep(2.6,3.,r)*(1.-smoothstep(8.,12.,r));
  float bright=pow(g,2.)*(.25+1.6*streak)*(1.5-heat);
  return vec4(c*bright, fade*(.35+.65*streak));
}
vec3 sky(vec3 d){
  vec3 c=vec3(.004,.007,.018)+vec3(.04,.02,.11)*pow(noise(d*3.),4.)*2.;
  vec3 g=d*90., id=floor(g);
  float s=step(.985,hash(id))*smoothstep(.35,0.,length(fract(g)-.5));
  return c+s*vec3(.6,.75,1.);
}
void main(){
  vec3 cam=dist*vec3(0, cos(inc), sin(inc));
  vec3 f=normalize(-cam), rt=vec3(1,0,0), up=cross(rt,f);
  vec2 s=(uv-.5)*vec2(16./9.,1.);
  s=mat2(cos(roll),sin(roll),-sin(roll),cos(roll))*s;
  vec3 p=cam, v=normalize(f+s.x*rt+s.y*up);
  vec3 h=cross(p,v); float h2=dot(h,h);
  vec3 col=vec3(0); float alpha=0.; bool captured=false;
  for(int i=0;i<500;i++){
    float r=length(p);
    if(r<1.){ captured=true; break; }
    if(r>40. && dot(p,v)>0.) break;
    float dt=clamp(.06*(r-.8),.02,1.);
    v+=-1.5*h2*p/pow(r,5.)*dt;   // light bending, Schwarzschild radius = 1
    vec3 np=p+v*dt;
    if(p.y*np.y<0.){             // crossed the disk plane
      vec4 d=disk(mix(p,np,p.y/(p.y-np.y)), normalize(v));
      col+=(1.-alpha)*d.a*d.rgb; alpha+=(1.-alpha)*d.a;
    }
    p=np;
    if(alpha>.99) break;
  }
  if(!captured) col+=(1.-alpha)*sky(normalize(v));
  o=vec4(1.-exp(-col*1.3),1);
}"""

POST = """#version 330
in vec2 uv; out vec4 o;
uniform sampler2D scene, font; uniform float ascii;
void main(){
  vec3 smooth_=texture(scene,uv).rgb;
  vec2 cells=vec2(160,60), c=floor(uv*cells);
  vec3 col=texture(scene,(c+.5)/cells).rgb;
  float lum=clamp(dot(col,vec3(.35,.5,.15))*1.5,0.,.999);
  vec2 f=fract(uv*cells);
  float glyph=texture(font,vec2((floor(lum*16.)+f.x)/16., f.y)).r;
  vec3 txt=glyph*min(col*1.6,1.);
  o=vec4(mix(smooth_,txt,ascii),1);
}"""

# time, inclination from the pole (deg), distance, roll (deg), ascii amount
TOUR = [(0,80,19,0,1),(5,81,15,0,1),(7.5,79,15,-3,0),(11,66,12,-6,0),(15,45,11,-4,0),
        (19,12,13,0,0),(22,2,13,0,0),(26,52,15,6,0),(30,62,19,14,0),(34,70,21,14,0),
        (38,82,24,10,0),(44.5,87,27,7,0)]

def tour(t):
    a = np.array(TOUR, float)
    return [float(np.interp(t, a[:, 0], a[:, i])) for i in range(1, 5)]

def make_font():
    import pygame
    pygame.font.init()
    font = pygame.font.Font(None, 30)
    atlas = pygame.Surface((16*16, 24))
    for i, ch in enumerate(" .:-=+1*7x3#5%8@"):
        g = font.render(ch, True, (255, 255, 255))
        atlas.blit(g, g.get_rect(center=(i*16 + 8, 12)))
    return pygame.image.tobytes(atlas, "RGB", True)

class Renderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.scene = ctx.program(vertex_shader=VERT, fragment_shader=SCENE)
        self.post = ctx.program(vertex_shader=VERT, fragment_shader=POST)
        quad = ctx.buffer(np.array([-1,-1, 1,-1, -1,1, 1,1], "f4").tobytes())
        self.v1 = ctx.vertex_array(self.scene, [(quad, "2f", "p")])
        self.v2 = ctx.vertex_array(self.post, [(quad, "2f", "p")])
        self.tex = ctx.texture((W, H), 3)
        self.fbo = ctx.framebuffer([self.tex])
        self.font = ctx.texture((256, 24), 3, make_font())
        self.post["scene"], self.post["font"] = 0, 1

    def draw(self, target, t, inc, dist, roll, ascii_):
        for k, v in dict(t=t, inc=np.radians(inc), dist=dist, roll=np.radians(roll)).items():
            self.scene[k] = float(v)
        self.fbo.use(); self.v1.render(moderngl.TRIANGLE_STRIP)
        target.use(); self.tex.use(0); self.font.use(1)
        self.post["ascii"] = float(ascii_); self.v2.render(moderngl.TRIANGLE_STRIP)

def export(ctx, path="black_hole.mp4"):
    import imageio.v2 as imageio
    r, out = Renderer(ctx), ctx.simple_framebuffer((W, H))
    with imageio.get_writer(path, fps=FPS, quality=8) as video:
        for i in range(int(DURATION*FPS)):
            t = i/FPS
            r.draw(out, t, *tour(t))
            img = np.frombuffer(out.read(), np.uint8).reshape(H, W, 3)
            video.append_data(img[::-1])
    print("saved", path)

def live():
    import pygame
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, True)
    pygame.display.set_mode((W, H), pygame.OPENGL | pygame.DOUBLEBUF)
    ctx = moderngl.create_context()
    r, clock = Renderer(ctx), pygame.time.Clock()
    t, clk, paused, auto = 0.0, 0.0, False, True
    inc, dist, roll, asc = tour(0)
    while True:
        dt = clock.tick(FPS)/1000
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE: paused = not paused
                if e.key == pygame.K_a: auto, asc = False, 1 - asc
                if e.key == pygame.K_t: auto, clk = True, 0.0
        k = pygame.key.get_pressed()
        dinc, dd = k[pygame.K_DOWN]-k[pygame.K_UP], k[pygame.K_RIGHT]-k[pygame.K_LEFT]
        if dinc or dd: auto = False
        inc = float(np.clip(inc + dinc*40*dt, 1, 179)); dist = float(np.clip(dist + dd*8*dt, 6, 30))
        if not paused:
            t += dt; clk = (clk + dt) % DURATION
        if auto: inc, dist, roll, asc = tour(clk)
        r.draw(ctx.screen, t, inc, dist, roll, asc)
        pygame.display.flip()

if __name__ == "__main__":
    if "--export" in sys.argv:
        export(moderngl.create_standalone_context())
    else:
        live()
