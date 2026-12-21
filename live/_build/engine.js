/* NDE Live Wallpaper Engine — WebGL2 shader + GPU-instanced particles.
 * Runs fully offline. Assets come from assets.js (data URLs), config from window.NDE_CONFIG.
 * URL options: ?fps=30  ?scale=0.75  ?particles=0.5  ?nomouse=1
 * In Wallpaper Engine the FPS limit from its settings applies (unless ?fps= is given).
 */
(function () {
  "use strict";
  const A = window.NDE_ASSETS, C = window.NDE_CONFIG || {};
  const Q = new URLSearchParams(location.search);
  const FPS = +Q.get("fps") || C.fps || 60;
  const SCALE = +Q.get("scale") || C.scale || 1;
  const PMUL = Q.has("particles") ? +Q.get("particles") : 1;
  const NOMOUSE = Q.has("nomouse");
  const CAPTURE = Q.has("capture");
  let frameDt = 1 / FPS;
  // Wallpaper Engine hands over its FPS limit (Settings > Performance) here. Registered right away,
  // before the assets load, so the first call is not missed. An explicit ?fps= wins.
  window.wallpaperPropertyListener = Object.assign(window.wallpaperPropertyListener || {}, {
    applyGeneralProperties(p) { if (p && p.fps > 0 && !Q.has("fps")) frameDt = 1 / p.fps; },
  });

  const canvas = document.createElement("canvas");
  document.body.appendChild(canvas);
  const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, premultipliedAlpha: false, preserveDrawingBuffer: Q.has("capture"), powerPreference: "high-performance" });
  if (!gl) { document.body.style.background = `url(${A.image}) center/cover`; return; }

  // ------------------------------------------------------------------ shaders
  const NOISE = `
  vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}
  vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}
  vec4 permute(vec4 x){return mod289(((x*34.)+1.)*x);}
  vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-0.85373472095314*r;}
  float snoise(vec3 v){
    const vec2 C=vec2(1./6.,1./3.);const vec4 D=vec4(0.,.5,1.,2.);
    vec3 i=floor(v+dot(v,C.yyy));vec3 x0=v-i+dot(i,C.xxx);
    vec3 g=step(x0.yzx,x0.xyz);vec3 l=1.-g;vec3 i1=min(g.xyz,l.zxy);vec3 i2=max(g.xyz,l.zxy);
    vec3 x1=x0-i1+C.xxx;vec3 x2=x0-i2+C.yyy;vec3 x3=x0-D.yyy;i=mod289(i);
    vec4 p=permute(permute(permute(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
    float n_=.142857142857;vec3 ns=n_*D.wyz-D.xzx;vec4 j=p-49.*floor(p*ns.z*ns.z);
    vec4 x_=floor(j*ns.z);vec4 y_=floor(j-7.*x_);vec4 x=x_*ns.x+ns.yyyy;vec4 y=y_*ns.x+ns.yyyy;vec4 h=1.-abs(x)-abs(y);
    vec4 b0=vec4(x.xy,y.xy);vec4 b1=vec4(x.zw,y.zw);vec4 s0=floor(b0)*2.+1.;vec4 s1=floor(b1)*2.+1.;vec4 sh=-step(h,vec4(0.));
    vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
    vec3 p0=vec3(a0.xy,h.x);vec3 p1=vec3(a0.zw,h.y);vec3 p2=vec3(a1.xy,h.z);vec3 p3=vec3(a1.zw,h.w);
    vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));p0*=norm.x;p1*=norm.y;p2*=norm.z;p3*=norm.w;
    vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m=m*m;
    return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));}
  float fbm(vec3 p){float f=0.,a=.5;for(int i=0;i<4;i++){f+=a*snoise(p);p=p*2.03+vec3(1.7,9.2,3.1);a*=.5;}return f;}
  float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
  float hash1(float n){return fract(sin(n)*43758.5453);}
  `;

  const BG_VS = `#version 300 es
  void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}`;

  const BG_FS = `#version 300 es
  precision highp float;
  uniform sampler2D uImg,uM1,uM2,uM3,uTile,uImgBg;
  uniform float uLayer,uFrontSky;
  uniform vec4 uMq; uniform float uMqPhase[10]; uniform float uMqScale[10]; uniform float uMqTop[10]; uniform float uMarquee,uMqSpeed,uMqGrey;
  uniform vec2 uRes,uImgRes,uPar,uEye0,uEye1,uRaySrc;
  uniform vec4 uLogo,uChevBox;
  uniform float uSharp,uTime,uZoom,uFade,uPulse,uFlare,uGlitchAmt,uSurge,uFlash;
  uniform float uHeat,uFlicker,uFlame,uGlow,uEyes,uSweep,uSweepPeriod,uSweepAngle,uRays,uRaySpread,uFog,uGrain,uVig,uCA,
                uShimmer,uChev,uWin,uRim,uPattern,uOrange,uWhiteBrush,uBeamMod,uDepth,uFilm,uScanBar,uLetters,uEmber;
  uniform vec3 uGlowCol,uEyeCol,uSweepCol,uRayCol,uFogCol,uFlameCol,uRimCol,uPatCol,uTint;
  out vec4 o;
  ${NOISE}
  vec2 coverUV(vec2 px){
    float s=max(uRes.x/uImgRes.x,uRes.y/uImgRes.y);
    vec2 iu=(px-uRes*.5)/(uImgRes*s)+.5;
    return (iu-.5)/uZoom+.5;
  }
  vec3 sampleTex(sampler2D img,vec2 uv,float ca){
    vec3 c;
    if(ca>0.){vec2 d=(uv-.5)*ca;c=vec3(texture(img,uv+d).r,texture(img,uv).g,texture(img,uv-d).b);}
    else c=texture(img,uv).rgb;
    if(uSharp>0.){
      vec2 tx=1./uImgRes;
      vec3 n=(texture(img,uv+vec2(tx.x,0.)).rgb+texture(img,uv-vec2(tx.x,0.)).rgb+texture(img,uv+vec2(0.,tx.y)).rgb+texture(img,uv-vec2(0.,tx.y)).rgb)*.25;
      c=clamp(c+(c-n)*uSharp,0.,1.);
    }
    return c;
  }
  vec3 sampleImg(vec2 uv,float ca){return sampleTex(uImg,uv,ca);}
  void main(){
    vec2 px=vec2(gl_FragCoord.x,uRes.y-gl_FragCoord.y);
    vec2 suv=px/uRes;
    vec2 iu=coverUV(px);
    float t=uTime;
    float asp=uImgRes.x/uImgRes.y;

    // --- depth parallax
    // default: one image, warped by the depth mask. Layer mode: the logo is a rigid front layer (alpha in M3.b)
    // over uImgBg (logo painted out), so it moves without stretching anything around it.
    float dep=texture(uM3,iu).g;
    vec2 iuF=iu+uPar*(.35+uDepth);
    iu+=uPar*(.35+dep*uDepth);
    if(uLayer>0.) iu=iuF-uPar*uDepth;

    // --- glitch slices
    float gA=uGlitchAmt;
    vec2 iuG=iu;
    if(gA>0.){
      float row=floor(iu.y*mix(18.,60.,hash1(floor(t*9.))));
      float r=hash(vec2(row,floor(t*24.)));
      if(r<.45*gA) iu.x+=(hash(vec2(row*1.3,floor(t*31.)))-.5)*.09*gA;
      float blk=hash(floor(iu*vec2(14.,9.))+floor(t*17.));
      if(blk<.06*gA) iu+=vec2(.02,-.01)*gA;
    }
    iuF+=iu-iuG;  // the front layer glitches along

    // --- heat haze (rises above fire)
    if(uHeat>0.){
      float hm=max(texture(uM1,iu).r,texture(uM1,iu+vec2(0.,.05)).r*.85);
      hm=max(hm,texture(uM1,iu+vec2(0.,.11)).r*.55);
      vec3 q=vec3(iu*vec2(7.,4.)*vec2(asp,1.)+vec2(0.,t*.9),t*.35);
      vec2 hn=vec2(snoise(q),snoise(q+vec3(31.,17.,0.)));
      iu+=hn*uHeat*.0042*hm*(1.+uSurge*.6)*(1.-smoothstep(0.,.3,texture(uM3,iu).r));
    }

    vec4 m1=texture(uM1,iu);
    vec4 m2=texture(uM2,iu);
    vec4 m3=texture(uM3,iu);
    float ca=uCA*gA*.012;
    vec3 col;
    vec2 iuE=iu;  // where the logo's own effects (eyes, flare) are looked up
    if(uLayer>0.){
      vec4 f3=texture(uM3,iuF);
      float fa=f3.b;
      col=mix(sampleTex(uImgBg,iu,ca),sampleImg(iuF,ca),fa);
      if(uFrontSky>0.){
        // front = skyline: windows (G) and rim light (B) ride on it, eyes + halo stay in the back owl
        vec4 m2f=texture(uM2,iuF);
        m2=vec4(m2.r*(1.-fa),m2f.g,m2f.b,1.);
        m3=vec4(m3.r*(1.-fa),m3.g,fa,1.);
      } else {
        m1=texture(uM1,iuF);                                  // halo + eyes follow the logo
        m2*=1.-fa;                                            // background effects stay behind it
        m3=vec4(max(m3.r*(1.-m3.b),f3.r*fa),m3.g,fa,1.);      // sweep: title from the back, logo from the front;
                                                              // G: what covers scrolling type (back layer)
        iuE=iuF;
      }
    } else col=sampleImg(iu,ca);
    vec3 base=col;
    float lum=dot(base,vec3(.2126,.7152,.0722));

    // --- living fire
    if(uFlicker>0.){
      float n1=fbm(vec3(iu*vec2(3.5*asp,2.6)+vec2(0.,t*.45),t*.22));
      float n2=snoise(vec3(iu*vec2(14.*asp,6.)+vec2(0.,t*1.8),t*.6));
      float k=n1*.85+n2*.25+.12*sin(t*6.7+iu.x*23.);
      col*=1.+uFlicker*m1.r*k*(1.+uSurge);
    }
    if(uFlame>0.){
      float ft=fbm(vec3(iu.x*6.*asp,iu.y*2.6+t*1.25,t*.3));
      ft=pow(max(ft+.15,0.),2.2);
      float ft2=pow(max(snoise(vec3(iu.x*16.*asp,iu.y*7.+t*2.6,t*.7)),0.),3.);
      col+=uFlameCol*(ft*1.6+ft2*.6)*m1.r*uFlame*(.8+uSurge*.9);
    }
    if(uEmber>0.){ // hot glowing floor
      float g=smoothstep(.62,1.05,iu.y)*(.55+.45*fbm(vec3(iu.x*4.*asp,t*.4,1.)));
      col+=uFlameCol*g*uEmber*(.6+uSurge*.6);
    }

    // --- swoosh shimmer
    if(uShimmer>0.){
      float flow=snoise(vec3(iu*vec2(2.5*asp,2.5)-vec2(t*.15,0.),t*.35))*.5+.5;
      float trav=exp(-pow((fract(dot(iu,vec2(.55,.45))-t*.09)-.5)/.05,2.));
      col+=base*m1.r*uShimmer*(smoothstep(.45,1.,flow)*1.6+trav*2.4);
    }

    // --- marquee: scrolling outlined type rows (alternating direction)
    float pv=m2.r;
    if(uMarquee>0.){
      // screen-space gradients taken here, in uniform control flow: inside the per-row branch below they
      // would be undefined at row edges, and the mip-mapped tile would pick wrong (blurry) levels there
      vec2 gx=dFdx(iu),gy=dFdy(iu);
      float k=floor((iu.y-uMq.x)/uMq.y+.5);
      int idx=int(k)+1;
      pv=0.;
      if(idx>=0&&idx<10){
        float ly=(iu.y-uMqTop[idx])/uMq.z;  // rows on whole pixels, where the original rows were
        if(ly>0.&&ly<1.){
          float dir=mod(k,2.)==0.?1.:-1.;
          float st=t<3.?t*t/6.:t-1.5;
          float x=iu.x/uMq.w*uMqScale[idx]+uMqPhase[idx]+dir*st*uMqSpeed;
          vec2 tg=vec2(uMqScale[idx]/uMq.w,1./uMq.z);
          pv=textureGrad(uTile,vec2(x,ly),gx*tg,gy*tg).r;
        }
      }
      float bmx=max(base.r,max(base.g,base.b));
      // hidden where the picture is not black, right behind the logo, and (layer mode) behind
      // everything that sits in front of the type: the logo's echo, the title, the brush strokes
      float occ=(1.-smoothstep(.02,.06,bmx))*(1.-smoothstep(.05,.6,m3.r))*(1.-uLayer*m3.g);
      pv*=occ;
      col+=vec3(1.)*pv*uMqGrey*uMarquee;
    }
    // --- background text pattern wave
    if(uPattern>0.){
      float w=sin((iu.x*asp*.8+iu.y*.55)*6.2831*1.2-t*1.1);
      float w2=sin((iu.x*asp*-.4+iu.y*.9)*6.2831*.7-t*.6);
      float sp=smoothstep(.75,1.,snoise(vec3(iu*vec2(22.*asp,22.),t*.8)));
      col+=uPatCol*pv*uPattern*(.12+smoothstep(.55,1.,w)*1.3+smoothstep(.8,1.,w2)*.7+sp*.6);
    }
    if(uOrange>0.){
      float hn=snoise(vec3(iu*vec2(9.*asp,9.)+vec2(t*.3,0.),t*.6));
      col+=base*m2.g*uOrange*(.25*uPulse+.35*max(hn,0.));
    }
    if(uWhiteBrush>0.){
      float hn=snoise(vec3(iu*vec2(9.*asp,9.)-vec2(t*.3,0.),t*.6));
      col+=base*m2.b*uWhiteBrush*.25*max(hn,0.);
    }
    if(uLetters>0.){
      col+=base*m2.g*uLetters*.18*uPulse;
      col+=vec3(1.,.42,.05)*m2.r*uLetters*(.12+.25*uPulse);
    }

    // --- chevrons run
    if(uChev>0.){
      float lx=(iu.x-uChevBox.x)/(uChevBox.z-uChevBox.x);
      float p=fract(t*.45)*1.6-.3;
      float band=exp(-pow((lx-p)/.08,2.));
      col=mix(col,col*.55,m2.r*uChev*.8);
      col+=vec3(1.,.97,.9)*m2.r*uChev*band*1.6;
    }
    // --- skyline windows
    if(uWin>0.){
      // smooth field, coarser than a window: every window flickers as a whole, no pixel blocks
      vec2 wu=uLayer>0.&&uFrontSky>0.?iuF:iu;
      float tw=smoothstep(-.35,.55,snoise(vec3(wu*vec2(70.*asp,70.),t*.35)));
      float bl=smoothstep(.72,.95,snoise(vec3(wu*vec2(38.*asp,38.)+19.,t*.9)));
      col+=vec3(1.,.78,.4)*m2.g*uWin*(tw*.9+bl*1.2);
      col*=1.-m2.g*uWin*(1.-tw)*.35;
    }
    if(uRim>0.){
      float s=.55+.45*sin(t*.6+iu.x*7.);
      col+=uRimCol*m2.b*uRim*s;
    }

    // --- god rays
    if(uRays>0.){
      vec2 v=(iu-uRaySrc)*vec2(asp,1.);
      float ang=atan(v.x,v.y);
      float dist=length(v);
      float r=snoise(vec3(ang*9.,t*.12,0.))*.5+.5;
      r+=(snoise(vec3(ang*26.,t*.25,5.))*.5+.5)*.6;
      r=pow(r/1.6,2.5);
      float cone=smoothstep(uRaySpread,0.,abs(ang));
      float fall=smoothstep(1.35,.0,dist)*smoothstep(0.,.08,dist);
      float shim=.75+.25*sin(t*.7)+.15*sin(t*1.9);
      col+=uRayCol*r*cone*fall*uRays*shim;
      if(uBeamMod>0.) col*=1.+(r-.3)*m2.r*uBeamMod;
    }

    // --- fog
    if(uFog>0.){
      float f=fbm(vec3(iu*vec2(1.8*asp,2.4)+vec2(t*.025,-t*.008),t*.04));
      float f2=fbm(vec3(iu*vec2(3.5*asp,4.)-vec2(t*.04,t*.01),t*.07+4.));
      float fog=smoothstep(-.1,.8,f*.65+f2*.45);
      vec3 fc=uFogCol*fog*uFog;
      col=1.-(1.-col)*(1.-fc);
    }

    // --- logo halo + breathing
    if(uGlow>0.){
      float outer=m1.g*(1.-smoothstep(0.,.7,m3.r));
      col+=uGlowCol*outer*uGlow*.5*(.3+.7*uPulse)*(1.+uSurge*.4);
      col+=col*m3.r*uGlow*.07*uPulse;
    }

    // --- light sweep across logo + type
    if(uSweep>0.){
      float ph=fract(t/uSweepPeriod);
      float sp=clamp(ph/.28,0.,1.);
      sp=sp*sp*(3.-2.*sp);
      vec2 lc=(iu-uLogo.xy)/max(uLogo.zw-uLogo.xy,vec2(1e-3));
      float c=dot(lc,vec2(cos(uSweepAngle),sin(uSweepAngle)));
      float pos=mix(-.6,1.6,sp);
      float band=exp(-pow((c-pos)/.06,2.))+exp(-pow((c-pos+.13)/.015,2.))*.6;
      band*=step(ph,.3);
      col+=(uSweepCol*.9+col*1.3)*band*m3.r*uSweep;
    }

    // --- eyes
    if(uEyes>0.){
      float idle=.65+.35*sin(t*1.7);
      col+=uEyeCol*m1.b*uEyes*(idle+uFlare*3.)*1.2;
      for(int i=0;i<2;i++){
        vec2 e=i==0?uEye0:uEye1;
        if(e.x<0.) continue;
        vec2 d=(iuE-e)*vec2(asp,1.)*1080.;
        float ball=exp(-length(d)*.045);
        float halo=exp(-length(d)*.012);
        float streak=exp(-abs(d.y)*.42)*exp(-abs(d.x)*.0035);
        float streak2=exp(-abs(d.y)*.12)*exp(-abs(d.x)*.012);
        col+=uEyeCol*uEyes*(ball*(.35+uFlare*1.6)+halo*(.08+uFlare*.35)+(streak*1.4+streak2*.25)*uFlare);
      }
    }

    // --- flash (big flare)
    col+=uGlowCol*uFlash*(.25+m1.g*.8);

    // --- film
    if(uFilm>0.){
      col*=1.+(hash1(floor(t*24.))-.5)*.06*uFilm;
      float sx=hash1(floor(t*8.));
      float scr=exp(-abs(iu.x-sx)*2600.)*step(.55,hash1(floor(t*8.)+3.))*.25;
      col+=scr*uFilm;
    }
    if(uScanBar>0.){
      float y=fract(t*.11)*1.5-.25;
      col+=col*exp(-pow((suv.y-y)/.004,2.))*uScanBar*1.5+col*exp(-pow((suv.y-y)/.06,2.))*uScanBar*.15;
    }

    col*=uTint;
    // vignette
    vec2 vv=(suv-.5)*vec2(1.,.9);
    col*=mix(1.,smoothstep(1.05,.45,length(vv)),uVig);
    // grain (kept off bright type)
    float gl2=dot(col,vec3(.3333));
    col+=(hash(px+fract(t*7.13)*vec2(311.,173.))-.5)*uGrain*(1.-smoothstep(.35,.8,gl2));
    o=vec4(col*uFade,1.);
  }`;

  const P_VS = `#version 300 es
  layout(location=0) in vec2 aCorner;
  layout(location=1) in vec4 aPV;
  layout(location=2) in vec4 aCol;
  layout(location=3) in vec2 aSD;
  uniform vec2 uRes,uImgRes,uPar;
  uniform float uZoom,uStretch,uPxScale;
  out vec2 vL; out vec4 vC;
  void main(){
    float s=max(uRes.x/uImgRes.x,uRes.y/uImgRes.y);
    vec2 iu=aPV.xy-uPar*(.35+aSD.y);
    iu=(iu-.5)*uZoom+.5;
    vec2 c=(iu-.5)*uImgRes*s+uRes*.5;
    vec2 vp=aPV.zw*uImgRes*s*uZoom;
    float sp=length(vp);
    vec2 dir=sp>1e-4?vp/sp:vec2(0.,1.);
    vec2 nrm=vec2(-dir.y,dir.x);
    float sz=aSD.x*uPxScale;
    float len=sz+sp*uStretch;
    vec2 p=c+dir*aCorner.y*len*.5+nrm*aCorner.x*sz*.5;
    vec2 cl=p/uRes*2.-1.; cl.y=-cl.y;
    gl_Position=vec4(cl,0.,1.);
    vL=aCorner; vC=aCol;
  }`;
  const P_FS = `#version 300 es
  precision highp float;
  in vec2 vL; in vec4 vC; out vec4 o;
  void main(){
    float d=dot(vL,vL);
    float a=exp(-d*3.2)+exp(-d*14.)*.9;
    a*=smoothstep(1.,.6,d);
    o=vec4(vC.rgb*vC.a*a,0.);
  }`;

  function sh(type, src) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function prog(vs, fs) {
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {}; const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const nm = gl.getActiveUniform(p, i).name; u[nm] = gl.getUniformLocation(p, nm); }
    return { p, u };
  }
  const BG = prog(BG_VS, BG_FS), PP = prog(P_VS, P_FS);

  // ------------------------------------------------------------------ textures
  function loadImg(src) { return new Promise((ok, err) => { const i = new Image(); i.onload = () => ok(i); i.onerror = err; i.src = src; }); }
  function tex(img, unit) {
    const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  function pixels(img) {
    const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
    const x = c.getContext("2d"); x.drawImage(img, 0, 0);
    return { w: c.width, h: c.height, d: x.getImageData(0, 0, c.width, c.height).data };
  }

  // ------------------------------------------------------------------ rng / envelopes
  let seed = 1337;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const R = (a, b) => a + (b - a) * Math.random();
  const lerp = (a, b, t) => a + (b - a) * t;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

  function heartbeat(t, period) {
    const p = (t % period) / period;
    const b1 = Math.exp(-Math.pow((p - 0.08) / 0.045, 2));
    const b2 = Math.exp(-Math.pow((p - 0.24) / 0.06, 2)) * 0.65;
    return clamp(0.25 + 0.75 * (b1 + b2) + 0.15 * Math.sin(t * 0.5), 0, 1.2);
  }
  class Burst {
    constructor(every, atk, dec) { this.every = every; this.atk = atk; this.dec = dec; this.next = R(every[0] * 0.3, every[1] * 0.5); this.t0 = -99; }
    value(t) {
      if (t >= this.next) { this.t0 = t; this.next = t + R(this.every[0], this.every[1]); }
      const d = t - this.t0;
      if (d < 0) return 0;
      if (d < this.atk) return d / this.atk;
      return Math.exp(-(d - this.atk) / this.dec);
    }
  }

  // ------------------------------------------------------------------ particles
  const STRIDE = 10; // x y vx vy r g b a size depth
  const PRESETS = {
    ember: { size: [1.6, 4.6], life: [2.5, 7], vy: [-0.05, -0.16], vx: [-0.02, 0.02], turb: 0.07, depth: [0.2, 1.0], spawn: "energy", stretch: 1 },
    bokeh: { size: [16, 46], life: [5, 10], vy: [-0.02, -0.06], vx: [-0.01, 0.01], turb: 0.02, depth: [1.6, 2.6], spawn: "energy", alpha: [0.05, 0.16] },
    spark: { size: [1.2, 2.4], life: [0.5, 1.4], vy: [-0.25, -0.5], vx: [-0.12, 0.12], turb: 0.3, depth: [0.4, 1.2], spawn: "energy", stretch: 1 },
    ash:   { size: [1.4, 3.2], life: [6, 12], vy: [0.008, 0.03], vx: [-0.01, 0.01], turb: 0.02, depth: [0.3, 1.5], spawn: "everywhere", color: [0.55, 0.5, 0.47], alpha: [0.25, 0.55] },
    dust:  { size: [1.2, 3.4], life: [6, 14], vy: [-0.006, 0.006], vx: [-0.006, 0.006], turb: 0.01, depth: [0.2, 1.8], spawn: "everywhere", color: [1, 1, 1], alpha: [0.2, 0.6] },
    mote:  { size: [6, 22], life: [6, 12], vy: [-0.008, 0.004], vx: [-0.006, 0.006], turb: 0.008, depth: [1.4, 2.4], spawn: "everywhere", color: [1, 1, 1], alpha: [0.03, 0.09] },
  };
  const FIRE_RAMP = [[1, 0.95, 0.75], [1, 0.62, 0.18], [1, 0.32, 0.05], [0.7, 0.08, 0.02]];
  function ramp(stops, x) {
    x = clamp(x, 0, 0.999) * (stops.length - 1);
    const i = Math.floor(x), f = x - i, a = stops[i], b = stops[i + 1];
    return [lerp(a[0], b[0], f), lerp(a[1], b[1], f), lerp(a[2], b[2], f)];
  }

  function makeSystem(groups, mask1, mask2) {
    const spawnSets = {};
    function buildSpawn(name, ch, src, thr) {
      const pts = [];
      for (let y = 0; y < src.h; y += 2) for (let x = 0; x < src.w; x += 2) {
        const v = src.d[(y * src.w + x) * 4 + ch] / 255;
        if (v > thr) pts.push([x / src.w, y / src.h, v]);
      }
      spawnSets[name] = pts;
    }
    buildSpawn("energy", 0, mask1, 0.35);
    buildSpawn("beam", 0, mask2, 0.15);
    function sampleMask(src, ch, u, v) {
      const x = clamp(Math.floor(u * src.w), 0, src.w - 1), y = clamp(Math.floor(v * src.h), 0, src.h - 1);
      return src.d[(y * src.w + x) * 4 + ch] / 255;
    }

    const all = [];
    groups.forEach((g) => {
      const P = Object.assign({}, PRESETS[g.type], g);
      P.count = Math.round(P.count * PMUL);
      for (let i = 0; i < P.count; i++) all.push({ P, life: 0, age: 0, x: 0, y: 0, vx: 0, vy: 0, s: 1, d: 1, a: 1, seed: Math.random() * 100, born: false });
    });
    const N = all.length;
    const data = new Float32Array(Math.max(N, 1) * STRIDE);

    function spawn(p, initial) {
      const P = p.P;
      let x, y;
      const set = spawnSets[P.spawn];
      if (P.spawn === "bottom") { x = Math.random(); y = R(0.92, 1.05); }
      else if (P.spawn === "rect") { x = R(P.rect[0], P.rect[2]); y = R(P.rect[1], P.rect[3]); }
      else if (set && set.length) { const s = set[(Math.random() * set.length) | 0]; x = s[0] + R(-0.004, 0.004); y = s[1] + R(-0.004, 0.004); }
      else { x = R(-0.05, 1.05); y = R(-0.05, 1.05); }
      p.x = x; p.y = y;
      p.vx = R(P.vx[0], P.vx[1]); p.vy = R(P.vy[0], P.vy[1]);
      p.s = R(P.size[0], P.size[1]); p.d = R(P.depth[0], P.depth[1]);
      p.life = R(P.life[0], P.life[1]); p.age = initial ? Math.random() * p.life : 0;
      p.a = P.alpha ? R(P.alpha[0], P.alpha[1]) : 1;
      p.seed = Math.random() * 100;
      p.hue = Math.random();
    }
    all.forEach((p) => spawn(p, true));

    function update(dt, t, surge) {
      for (let i = 0; i < N; i++) {
        const p = all[i], P = p.P;
        p.age += dt * (P.spawn === "energy" ? 1 + surge * 0.6 : 1);
        if (p.age >= p.life || p.y < -0.12 || p.y > 1.15 || p.x < -0.15 || p.x > 1.15) spawn(p, false);
        const k = p.age / p.life;
        const tx = Math.sin(p.y * 9 + t * 1.1 + p.seed) + Math.sin(p.y * 23 + t * 2.3 + p.seed * 2) * 0.5;
        const ty = Math.cos(p.x * 11 + t * 0.9 + p.seed);
        const ax = tx * P.turb, ay = ty * P.turb * 0.4;
        const lift = P.spawn === "energy" ? 1 + surge * 0.8 : 1;
        const vx = p.vx + ax * (P.type === "ember" ? 0.6 : 1);
        const vy = (p.vy + ay) * lift;
        p.x += vx * dt; p.y += vy * dt;
        const fade = Math.min(1, k * 8) * Math.pow(1 - k, 1.3);
        let r, g, b, a;
        if (P.type === "ember" || P.type === "spark" || P.type === "bokeh") {
          const c = ramp(P.ramp || FIRE_RAMP, k * 0.9 + p.hue * 0.25);
          const fl = 0.65 + 0.35 * Math.sin(t * (9 + p.seed % 7) + p.seed * 5);
          r = c[0]; g = c[1]; b = c[2];
          a = fade * fl * (P.alpha ? p.a : 1.15) * (P.gain || 1);
        } else {
          const c = P.color;
          const tw = 0.55 + 0.45 * Math.sin(t * (0.8 + p.seed % 2) + p.seed * 3);
          r = c[0]; g = c[1]; b = c[2];
          a = fade * p.a * tw * (P.gain || 1);
          if (P.beam) a *= 0.15 + 2.2 * sampleMask(mask2, 0, p.x, p.y);
        }
        const o = i * STRIDE;
        data[o] = p.x; data[o + 1] = p.y; data[o + 2] = vx * (P.stretch ? 1 : 0); data[o + 3] = vy * (P.stretch ? 1 : 0);
        data[o + 4] = r; data[o + 5] = g; data[o + 6] = b; data[o + 7] = a; data[o + 8] = p.s; data[o + 9] = p.d;
      }
    }
    return { N, data, update };
  }

  // ------------------------------------------------------------------ setup
  let tileReady = false;
  Promise.all([loadImg(A.image), loadImg(A.mask1), loadImg(A.mask2), loadImg(A.mask3), A.imageBg ? loadImg(A.imageBg) : null]).then(([img, m1, m2, m3, imgBg]) => {
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    tex(img, 0); tex(m1, 1); tex(m2, 2); tex(m3, 3);
    if (imgBg) tex(imgBg, 5);
    if (A.tile) loadImg(A.tile).then((ti) => {
      tex(ti, 4); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      tileReady = true;  // keeps tex()'s mip-mapping: the 2x tile is minified, smooth while it moves
    });
    const sys = makeSystem(C.particles || [], pixels(m1), pixels(m2));

    // particle buffers
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const inst = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, inst);
    gl.bufferData(gl.ARRAY_BUFFER, sys.data.byteLength, gl.DYNAMIC_DRAW);
    const B = STRIDE * 4;
    [[1, 4, 0], [2, 4, 16], [3, 2, 32]].forEach(([loc, n, off]) => {
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, B, off); gl.vertexAttribDivisor(loc, 1);
    });
    gl.bindVertexArray(null);
    const emptyVao = gl.createVertexArray();

    const meta = A.meta, E = meta.eyes || [];
    const fx = Object.assign({
      heat: 0, flicker: 0, flame: 0, glow: 0, eyes: 0, sweep: 0, sweepPeriod: 9, sweepAngle: 0.5, rays: 0, raySpread: 0.6, fog: 0,
      grain: 0.03, vig: 0.35, ca: 0.6, sharp: 0.45, shimmer: 0, chev: 0, win: 0, rim: 0, pattern: 0, orange: 0, whiteBrush: 0, beamMod: 0,
      depth: 1.6, film: 0, scanBar: 0, letters: 0, ember: 0,
      glowCol: [1, 0.35, 0.05], eyeCol: [1, 0.95, 0.85], sweepCol: [1, 0.9, 0.7], rayCol: [1, 1, 1], fogCol: [0.5, 0.5, 0.5],
      flameCol: [1, 0.35, 0.05], rimCol: [1, 0.6, 0.2], patCol: [1, 0.45, 0.1], tint: [1, 1, 1], raySrc: [0.75, -0.1], chevBox: [0, 0, 1, 1],
    }, C.fx || {});
    (Q.get("off") || "").split(/[,|]/).filter(Boolean).forEach((k) => (fx[k] = 0));

    const pulseP = C.pulsePeriod || 2.6;
    const flareB = new Burst(C.flareEvery || [6, 11], 0.12, 0.9);
    const glitchB = new Burst(C.glitchEvery || [1e9, 1e9], 0.01, 0.12);
    const flashB = new Burst(C.flashEvery || [1e9, 1e9], 0.05, 0.6);

    // mouse parallax
    let mx = 0, my = 0, tx = 0, ty = 0, lastMove = -10;
    if (!NOMOUSE) window.addEventListener("mousemove", (e) => {
      tx = (e.clientX / innerWidth - 0.5); ty = (e.clientY / innerHeight - 0.5); lastMove = performance.now() / 1000;
    });

    let W = 0, H = 0;
    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2) * SCALE;
      W = Math.max(1, Math.round(innerWidth * dpr)); H = Math.max(1, Math.round(innerHeight * dpr));
      canvas.width = W; canvas.height = H;
    }
    resize(); addEventListener("resize", resize);

    const t0 = performance.now() / 1000;
    let last = t0, acc = 0;

    function frame() {
      requestAnimationFrame(frame);
      const now = performance.now() / 1000;
      acc += now - last; last = now;
      if (acc < frameDt * 0.92) return;
      const dt = Math.min(acc, 0.1); acc = 0;
      draw(now - t0, dt, now - lastMove > 4);
    }

    function draw(t, dt, idle) {
      // idle drift when mouse is still
      const ix = idle ? Math.sin(t * 0.13) * 0.35 : tx, iy = idle ? Math.sin(t * 0.09 + 1) * 0.25 : ty;
      mx += (ix - mx) * Math.min(1, dt * 2.2); my += (iy - my) * Math.min(1, dt * 2.2);
      const par = (C.parallax ?? 0.009);
      const parX = mx * par, parY = my * par;
      const zoom = (C.zoom || 1.03) + Math.sin(t * 0.11) * 0.006;

      const pulse = heartbeat(t, pulseP);
      const flare = flareB.value(t);
      let gl_ = glitchB.value(t); gl_ = gl_ > 0.05 ? gl_ * (Math.random() < 0.7 ? 1 : 0.2) : 0;
      const surge = Math.max(0, Math.sin(t * 0.37) * 0.6 + Math.sin(t * 0.91 + 2) * 0.4) * (C.surge ?? 1);
      const flash = flashB.value(t);
      const fade = clamp(t / 1.6, 0, 1);

      gl.viewport(0, 0, W, H);
      gl.disable(gl.BLEND);
      gl.useProgram(BG.p);
      const u = BG.u;
      gl.uniform1i(u.uImg, 0); gl.uniform1i(u.uM1, 1); gl.uniform1i(u.uM2, 2); gl.uniform1i(u.uM3, 3); gl.uniform1i(u.uTile, 4);
      gl.uniform1i(u.uImgBg, 5); gl.uniform1f(u.uLayer, imgBg ? 1 : 0);
      if (u.uFrontSky) gl.uniform1f(u.uFrontSky, C.front === "skyline" ? 1 : 0);
      const MQ = meta.marquee;
      if (MQ && u.uMarquee) {
        gl.uniform1f(u.uMarquee, tileReady ? (fx.marquee ?? 1) : 0);
        gl.uniform4f(u.uMq, MQ.y0, MQ.sp, MQ.th, MQ.period);
        gl.uniform1fv(u["uMqPhase[0]"], MQ.phases); gl.uniform1fv(u["uMqScale[0]"], MQ.scales || MQ.phases.map(() => 1));
        gl.uniform1fv(u["uMqTop[0]"], MQ.tops || MQ.phases.map((_, i) => MQ.y0 + (i - 1) * MQ.sp - MQ.th / 2));
        gl.uniform1f(u.uMqSpeed, fx.mqSpeed ?? 0.045); gl.uniform1f(u.uMqGrey, fx.mqGrey ?? 0.2);
      } else if (u.uMarquee) gl.uniform1f(u.uMarquee, 0);
      gl.uniform2f(u.uRes, W, H); gl.uniform2f(u.uImgRes, meta.w, meta.h); gl.uniform2f(u.uPar, parX, parY);
      gl.uniform2f(u.uEye0, E[0] ? E[0][0] : -1, E[0] ? E[0][1] : -1); gl.uniform2f(u.uEye1, E[1] ? E[1][0] : -1, E[1] ? E[1][1] : -1);
      gl.uniform2fv(u.uRaySrc, fx.raySrc);
      gl.uniform4fv(u.uLogo, fx.logoBox || meta.logo); gl.uniform4fv(u.uChevBox, fx.chevBox);
      gl.uniform1f(u.uTime, t); gl.uniform1f(u.uSharp, fx.sharp); gl.uniform1f(u.uZoom, zoom); gl.uniform1f(u.uFade, fade * fade);
      gl.uniform1f(u.uPulse, pulse); gl.uniform1f(u.uFlare, flare); gl.uniform1f(u.uGlitchAmt, gl_);
      gl.uniform1f(u.uSurge, surge); gl.uniform1f(u.uFlash, flash);
      const F = { uHeat: "heat", uFlicker: "flicker", uFlame: "flame", uGlow: "glow", uEyes: "eyes", uSweep: "sweep", uSweepPeriod: "sweepPeriod",
        uSweepAngle: "sweepAngle", uRays: "rays", uRaySpread: "raySpread", uFog: "fog", uGrain: "grain", uVig: "vig", uCA: "ca", uShimmer: "shimmer",
        uChev: "chev", uWin: "win", uRim: "rim", uPattern: "pattern", uOrange: "orange", uWhiteBrush: "whiteBrush", uBeamMod: "beamMod",
        uDepth: "depth", uFilm: "film", uScanBar: "scanBar", uLetters: "letters", uEmber: "ember" };
      for (const k in F) if (u[k]) gl.uniform1f(u[k], fx[F[k]]);
      const V = { uGlowCol: "glowCol", uEyeCol: "eyeCol", uSweepCol: "sweepCol", uRayCol: "rayCol", uFogCol: "fogCol", uFlameCol: "flameCol",
        uRimCol: "rimCol", uPatCol: "patCol", uTint: "tint" };
      for (const k in V) if (u[k]) gl.uniform3fv(u[k], fx[V[k]]);
      gl.bindVertexArray(emptyVao);
      gl.drawArrays(gl.TRIANGLES, 0, 3);

      if (sys.N) {
        sys.update(dt, t, surge);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
        gl.useProgram(PP.p);
        gl.uniform2f(PP.u.uRes, W, H); gl.uniform2f(PP.u.uImgRes, meta.w, meta.h); gl.uniform2f(PP.u.uPar, parX, parY);
        gl.uniform1f(PP.u.uZoom, zoom); gl.uniform1f(PP.u.uStretch, C.stretch ?? 0.05);
        gl.uniform1f(PP.u.uPxScale, (H / 1080) * fade);
        gl.bindVertexArray(vao);
        gl.bindBuffer(gl.ARRAY_BUFFER, inst);
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, sys.data);
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, sys.N);
        gl.bindVertexArray(null);
      }
    }
    if (CAPTURE) {
      flareB.next = 5.6; // guarantee an eye flare inside the capture window
      window.__ndeRender = (t, dt) => { draw(t, dt, true); gl.finish(); return true; };
    } else requestAnimationFrame(frame);
    window.__ndeReady = true;
  }).catch((e) => { console.error(e); document.body.style.background = `url(${A.image}) center/cover`; });
})();
