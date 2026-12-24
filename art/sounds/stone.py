"""Physical stone sounds, computed from nothing: no recordings, no oscillators tuned by ear.

Body     an irregular 3D shape of a given stone. Its vibration modes come from the equations of
         elasticity (Rayleigh-Ritz on polynomials, the method used to measure rock samples).
         The six zero-frequency modes are the stone moving as a whole, so it can also fall and rock.
simulate bodies touch at points through Hertz contact. Bounces, chatter and settling are results,
         not things written into the timing. Hands are soft pads that push, hold and let go.
radiate  each patch of surface moves air; the sum at a microphone 40 cm away is the sound.
"""
import ctypes, hashlib, os, subprocess, tempfile
import numpy as np
from numpy.polynomial import legendre as L
from scipy.linalg import eigh
from scipy.signal import resample_poly, butter, sosfilt
SR, OV = 48000, 8; FS = SR * OV; DT = 1 / FS; MIC = np.array([.12, -.22, .36])
# density, Young's modulus, Poisson, Q (how long it rings)
MAT = dict(granite=(2650, 52e9, .24, 110), basalt=(2900, 70e9, .25, 170), jasper=(2620, 78e9, .12, 210), slate=(2750, 62e9, .22, 190),
           limestone=(2500, 38e9, .27, 90), stoneware=(2350, 48e9, .20, 330), porcelain=(2400, 68e9, .21, 480), soapstone=(2750, 26e9, .27, 45))
C = r"""
#include <math.h>
void run(int M,int K,int X,long n,const double*w2,const double*c,const double*g,double*q,double*v,const double*G,const double*gap,const double*k,const double*d,
 const int*type,const double*tie,const double*XG,const double*Xf,int xdec,const double*A0,const double*A1,double*out,double*flog,double dt){
 double f[M],a[M]; double jp=0;
 for(long t=0;t<n;t++){
  for(int i=0;i<M;i++) f[i]=g[i]-w2[i]*q[i]-c[i]*v[i];
  double fs=0;
  for(int j=0;j<K;j++){ const double*Gj=G+(long)j*M; double x=0,s=0; for(int i=0;i<M;i++){x+=Gj[i]*q[i];s+=Gj[i]*v[i];}
   double F;
   if(type[j]){F=-k[j]*x-d[j]*s; if(t*dt>tie[j]) F*=exp(-(t*dt-tie[j])/.012);}
   else {double p=-(gap[j]+x); if(p<=0) continue; F=k[j]*p*sqrt(p)*(1-d[j]*s); if(F<0)F=0; fs+=F;}
   for(int i=0;i<M;i++) f[i]+=Gj[i]*F; }
  for(int j=0;j<X;j++){ long b=t/xdec; double u=(double)(t%xdec)/xdec; double F=Xf[j*(n/xdec+2)+b]*(1-u)+Xf[j*(n/xdec+2)+b+1]*u; const double*Gj=XG+(long)j*M; for(int i=0;i<M;i++) f[i]+=Gj[i]*F; }
  double p=0; for(int i=0;i<M;i++){ p+=A0[i]*f[i]+A1[i]*v[i]; v[i]+=dt*f[i]; q[i]+=dt*v[i]; }
  out[t]=p; flog[t]=fs; } }
"""
def _lib():
    p = os.path.join(tempfile.gettempdir(), "stone-" + hashlib.sha1(C.encode()).hexdigest()[:10] + f"-{os.getuid()}.so")
    if not os.path.exists(p): subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", "-xc", "-", "-o", p, "-lm"], input=C.encode(), check=True)
    return ctypes.CDLL(p)
LIB = None
def basis(P, S, N):
    """Legendre products up to total degree N, and their gradients, at points P scaled by S."""
    idx = [(i, j, k) for i in range(N + 1) for j in range(N + 1 - i) for k in range(N + 1 - i - j)]; I = np.array(idx)
    V = []; D = []
    for a in range(3):
        x = P[:, a] / S[a]; V.append(L.legvander(x, N)); D.append(np.stack([L.legval(x, L.legder(np.eye(N + 1)[n])) if n else 0 * x for n in range(N + 1)], 1) / S[a])
    v = [V[a][:, I[:, a]] for a in range(3)]; d = [D[a][:, I[:, a]] for a in range(3)]
    return v[0] * v[1] * v[2], (d[0] * v[1] * v[2], v[0] * d[1] * v[2], v[0] * v[1] * d[2])
class Body:
    def _solve(s, P, W, S, mat, N, fmax, seed):
        rho, E, nu, Q = MAT[mat]; s.S, s.N, s.mat = S, N, mat; lam = E * nu / (1 + nu) / (1 - 2 * nu); mu = E / 2 / (1 + nu)
        B, D = basis(P, S, N); n = B.shape[1]; w = W[:, None]; M0 = rho * B.T @ (w * B); K = np.zeros((3 * n, 3 * n)); M = np.zeros_like(K)
        T = [[D[a].T @ (w * D[b]) for b in range(3)] for a in range(3)]; tr = mu * (T[0][0] + T[1][1] + T[2][2])
        for a in range(3):
            M[a * n:a * n + n, a * n:a * n + n] = M0
            for b in range(3): K[a * n:a * n + n, b * n:b * n + n] = lam * T[a][b] + mu * T[b][a] + (tr if a == b else 0)
        M[np.diag_indices(3 * n)] += 1e-9 * np.trace(M) / 3 / n
        e, U = eigh((K + K.T) / 2, (M + M.T) / 2); f = np.sqrt(np.maximum(e, 0)) / 2 / np.pi; keep = f < fmax; f, U = f[keep], U[:, keep]; f[:6] = 0
        s.f, s.n = f, n; s.U = U; s.mass = rho * W.sum(); r = np.random.default_rng(seed)
        q = Q * np.exp(r.normal(0, .28, len(f))) * (1 + (f / 9000)) ** -.35; s.c = 2 * np.pi * f / q
        s.grav = -9.81 * rho * (w * B).sum(0) @ U[2 * n:3 * n]
    def at(s, P):
        """Mode shapes (points, xyz, modes)."""
        B, _ = basis(np.atleast_2d(P), s.S, s.N); return np.stack([B @ s.U[a * s.n:(a + 1) * s.n] for a in range(3)], 1)
    def _surface(s, P, n, dS): s.sp, s.sn, s.ds = P, n, dS; s.phin = np.einsum("pam,pa->pm", s.at(P), n) * dS[:, None]
    def radiate(s, origin, back=1.0):
        """How strongly each mode is heard: a sum over the surface with real distances and cancellation."""
        r = np.linalg.norm(s.sp + origin - MIC, axis=1); r0 = r.min(); w = 2 * np.pi * s.f; face = np.einsum("pa,pa->p", s.sn, MIC - s.sp - origin) / r; g = np.where(face > 0, 1, back) * 1.2 / (4 * np.pi * r)
        H = (g[:, None] * s.phin * np.exp(-1j * np.outer((r - r0) / 343, w))).sum(0); return H.real, H.imag * w
class Stone(Body):
    """Rounded, slightly lumpy. a b c are half sizes in metres; p=2 is an egg, 6 is nearly a tile."""
    def __init__(s, a, b, c, mat, p=2.4, lump=.05, seed=0, N=9, fmax=19000):
        r = np.random.default_rng(seed); s.ax = np.array([a, b, c]); s.p = p; s.l = [(r.normal(size=3) * r.uniform(1, 2.6), r.uniform(0, 6.28), lump * r.normal()) for _ in range(7)]
        nd = 1300; k = np.arange(nd) + .5; z = 1 - 2 * k / nd; ph = np.pi * (1 + 5 ** .5) * k; d = np.stack([np.sqrt(1 - z * z) * np.cos(ph), np.sqrt(1 - z * z) * np.sin(ph), z], 1)
        x, w = L.leggauss(11); x = (x + 1) / 2; w = w / 2; R = s.R(d)
        P = (d[:, None] * (x * R[:, None])[..., None] * s.ax).reshape(-1, 3); W = (4 * np.pi / nd * R[:, None] ** 3 * x ** 2 * w * a * b * c).ravel()
        s._solve(P, W, np.abs(P).max(0) * 1.02, mat, N, fmax, seed + 99)
        e = 1e-4; h = lambda y: np.linalg.norm(y, axis=1) / s.R(y / np.linalg.norm(y, axis=1)[:, None]); y = d * R[:, None]
        g = np.stack([(h(y + e * np.eye(3)[i]) - h(y - e * np.eye(3)[i])) / 2 / e for i in range(3)], 1) / s.ax; gl = np.linalg.norm(g, axis=1)
        s._surface(y * s.ax, g / gl[:, None], 4 * np.pi / nd * R ** 3 * a * b * c * gl)
    def R(s, d): return (np.abs(d) ** s.p).sum(1) ** (-1 / s.p) * (1 + sum(A * np.sin(d @ k + p) for k, p, A in s.l))
    def face(s, x, y, up=1):
        """The surface point above or below (x, y), given as fractions of the half sizes."""
        lo, hi = 0, 1.5
        for _ in range(40):
            m = (lo + hi) / 2; v = np.array([[x, y, up * m]]); l = np.linalg.norm(v)
            if l < s.R(v / l)[0]: lo = m
            else: hi = m
        return np.array([x, y, up * lo]) * s.ax
class Bowl(Body):
    """Thrown pot: rim radius r, height h, wall t, not quite round."""
    def __init__(s, r, h, t, mat, foot=.55, seed=0, N=10, fmax=17000, base=1.5):
        g = np.random.default_rng(seed); nu, nf, nt = 30, 40, 5; x, wx = L.leggauss(nu); u = (x + 1) / 2; y, wy = L.leggauss(nt); y = y / 2; fi = np.arange(nf) * 2 * np.pi / nf; o = g.uniform(0, 6.28, 3)
        def mid(u): # profile: flat base then a curved wall
            v = np.clip((u - .3) / .7, 0, 1); q = u < .3; return np.where(q, r * foot * u / .3, r * (foot + (1 - foot) * np.sin(v * np.pi / 2) ** .8)), np.where(q, 0, h * (1 - np.cos(v * np.pi / 2)) ** .85)
        def X(u, y, f):
            e = 1e-3; R, Z = mid(u); R1, Z1 = mid(u + e); R0, Z0 = mid(u - e); T = np.hypot(R1 - R0, Z1 - Z0) + 1e-12; n = ((Z1 - Z0) / T, -(R1 - R0) / T); th = t * (1 + (base - 1) * np.exp(-(u / .33) ** 4)); rr = np.maximum(R + n[0] * y * th, 1e-5) * (1 + .012 * np.cos(2 * f + o[0]) + .007 * np.cos(3 * f + o[1])); return np.stack([rr * np.cos(f), rr * np.sin(f), Z + n[1] * y * th - h / 2], -1)
        U, Y, F = np.meshgrid(u, y, fi, indexing="ij"); P = X(U, Y, F); e = 1e-4; d = [(X(U + e * (i == 0), Y + e * (i == 1), F + e * (i == 2)) - X(U - e * (i == 0), Y - e * (i == 1), F - e * (i == 2))) / 2 / e for i in range(3)]
        J = np.abs(np.einsum("...a,...a", np.cross(d[0], d[1]), d[2])); W = J * (wx / 2)[:, None, None] * (wy / 2)[None, :, None] * 2 * np.pi / nf; P = P.reshape(-1, 3); s.X = X; s.h = h
        s._solve(P, W.ravel(), np.abs(P).max(0) * 1.05, mat, N, fmax, seed + 99)
        Q = []; n = []; A = []
        for sg in (-.5, .5):
            U2, F2 = np.meshgrid(u, fi, indexing="ij"); Y2 = 0 * U2 + sg; p = X(U2, Y2, F2); a = (X(U2 + e, Y2, F2) - X(U2 - e, Y2, F2)) / 2 / e; b = (X(U2, Y2, F2 + e) - X(U2, Y2, F2 - e)) / 2 / e; cr = np.cross(a, b); l = np.linalg.norm(cr, axis=-1) + 1e-15; o2 = p - X(U2, 0 * U2, F2)
            cr = cr / l[..., None]; cr *= np.sign((cr * o2).sum(-1))[..., None]; Q.append(p.reshape(-1, 3)); n.append(cr.reshape(-1, 3)); A.append((l * (wx / 2)[:, None] * 2 * np.pi / nf).ravel())
        s._surface(np.concatenate(Q), np.concatenate(n), np.concatenate(A))
    def pt(s, u, f, side=.5): return s.X(np.array(float(u)), np.array(side), np.array(float(f)))
class Bench:
    """The wooden table under everything. A few broad, dead resonances: this is the weight in the sound."""
    def __init__(s, seed=0, lo=75, hi=950, n=16, mass=9., q=9):
        r = np.random.default_rng(seed); s.f = np.sort(lo * (hi / lo) ** ((np.arange(n) + r.uniform(0, .9, n)) / n)); s.c = 2 * np.pi * s.f / (q * np.exp(r.normal(0, .25, n))); s.grav = np.zeros(n); s.mass = mass; s.k = r.normal(size=(n, 2)) * 9; s.o = r.uniform(0, 6.28, n)
        s.A = 1.2 * .16 / (4 * np.pi * .5) / np.sqrt(mass) * r.choice([-1, 1], n) * r.uniform(.35, 1, n)
    def at(s, P): P = np.atleast_2d(P); z = np.cos(P[:, :2] @ s.k.T + s.o) * np.sqrt(2 / s.mass); o = np.zeros((len(P), 3, len(s.f))); o[:, 2] = z; return o
    def radiate(s, origin=None, back=1): return s.A, 0 * s.A
class Scene:
    def __init__(s): s.b = []; s.o = []; s.back = []; s.v = {}; s.K = []; s.X = []
    def add(s, body, origin=(0, 0, 0), vel=(0, 0, 0), spin=(0, 0), back=1.0): s.b.append(body); s.o.append(np.array(origin, float)); s.back.append(back); s.v[len(s.b) - 1] = (np.array(vel, float), spin); return len(s.b) - 1
    def touch(s, a, pa, b, pb, gap=0., R=.006, loss=.25, dirn=(0, 0, 1), soft=1.):
        """a rests on b. dirn points from b to a. R is how blunt the touching spot is; soft < 1 is a weathered or padded skin."""
        Es = lambda m: MAT[m][1] / (1 - MAT[m][2] ** 2); E = 1 / (1 / Es(s.b[a].mat) + 1 / Es(s.b[b].mat)); s.K.append((a, pa, b, pb, gap, 4 / 3 * E * .5 * soft * R ** .5, loss, 0, 9e9, dirn))
    def pad(s, a, pa, k, c, b=None, pb=None, until=9e9, dirn=(0, 0, 1)): s.K.append((a, pa, b, pb, 0, k, c, 1, until, dirn))
    def push(s, a, pa, F, b=None, pb=None, dirn=(0, 0, 1)): s.X.append((a, pa, b, pb, F, dirn))   # F sampled at 48 kHz
    def run(s, secs):
        global LIB; LIB = LIB or _lib(); of = np.cumsum([0] + [len(b.f) for b in s.b]); M = of[-1]; n = int(secs * SR) * OV; cat = lambda k: np.concatenate([getattr(b, k) for b in s.b]).astype(float)
        w2 = (2 * np.pi * cat("f")) ** 2; c = cat("c"); g = cat("grav"); q = np.zeros(M); v = np.zeros(M); A0 = np.zeros(M); A1 = np.zeros(M)
        for i, b in enumerate(s.b):
            r, im = b.radiate(s.o[i], s.back[i]); A0[of[i]:of[i + 1]] = r; A1[of[i]:of[i + 1]] = im
            vel, sp = s.v[i]
            if np.any(vel) or np.any(sp): # project a whole-body motion on the rigid modes
                P = b.sp; want = vel + np.stack([0 * P[:, 0], 0 * P[:, 0], P[:, 1] * sp[0] + P[:, 0] * sp[1]], 1); H = b.at(P)[:, :, :6].reshape(-1, 6); v[of[i]:of[i] + 6] = np.linalg.lstsq(H, want.ravel(), rcond=None)[0]
        def G(a, pa, b, pb, d):
            r = np.zeros(M); r[of[a]:of[a + 1]] = np.array(d, float) @ s.b[a].at(pa)[0]
            if b is not None: r[of[b]:of[b + 1]] -= np.array(d, float) @ s.b[b].at(pb)[0]
            return r
        K = s.K; GG = np.array([G(*x[:4], x[9]) for x in K]) if K else np.zeros((1, M)); col = lambda i, t=float: np.array([x[i] for x in K], dtype=t)
        XG = np.array([G(*x[:4], x[5]) for x in s.X]) if s.X else np.zeros((1, M)); m = n // OV + 2; XF = np.array([np.r_[x[4], np.zeros(m)][:m] for x in s.X]).astype(float) if s.X else np.zeros((1, m)); out = np.zeros(n); fl = np.zeros(n); p = lambda x: np.ascontiguousarray(x).ctypes.data_as(ctypes.c_void_p)
        ar = [w2, c, g, q, v, GG, col(4), col(5), col(6), col(7, np.int32), col(8), XG, XF, A0, A1]
        ar = [np.ascontiguousarray(x) for x in ar]; P = [p(x) for x in ar]
        LIB.run(int(M), len(K), len(s.X), ctypes.c_long(n), *P[:13], OV, *P[13:], p(out), p(fl), ctypes.c_double(DT)); assert np.isfinite(out).all(), "unstable"
        s.force = fl; return resample_poly(out, 1, OV)
def room(seed=3, size=(3.4, 4.3, 2.5), rt=.22, wet=1.0):
    """A small furnished room: the first echoes from real wall distances, then a short dark tail."""
    r = np.random.default_rng(seed); src = np.array([1.5, 1.7, .78]); mic = src + MIC; h = np.zeros(int(.34 * SR)); h[0] = 1; d0 = np.linalg.norm(MIC); spec = []
    for i in range(-2, 3):
        for j in range(-2, 3):
            for k in range(-1, 2):
                if i == j == k == 0: continue
                im = np.array([(src[a] if n % 2 == 0 else size[a] - src[a]) + n * size[a] for a, n in enumerate((i, j, k))]); d = np.linalg.norm(im - mic); o = abs(i) + abs(j) + abs(k); t = (d - d0) / 343 * SR
                if t < len(h) - 99 and t > 1: spec.append((t + r.normal(0, 6), d0 / d * .62 ** o * wet, 9000 / (1 + 1.1 * o)))
    for t, a, fc in spec:
        x = np.zeros(400); x[int(t % 1 > .5)] = a; x = sosfilt(butter(1, fc, fs=SR, output="sos"), x); i = int(t); h[i:i + 400] += x[:len(h) - i]
    t = np.arange(len(h)) / SR; n = sosfilt(butter(1, [180, 3200], "band", fs=SR, output="sos"), r.normal(size=len(h))); h += wet * .011 * n / n.std() * 10 ** (-3 * t / rt) * np.clip(t / .012, 0, 1); return h
def rub(rng, secs, speed, load, body=.0011, fine=2.6e-5, patches=3):
    """Force between two rough faces sliding: a fixed random landscape, read at the speed the hand moves."""
    n = int(secs * SR); up = 4; sp = np.interp(np.arange(n * up) / up, np.arange(n), speed[:n]); x = np.cumsum(sp) / SR / up; o = []
    dx = 3e-6; N = int(x[-1] / dx) + 4096; k = np.fft.rfftfreq(N, dx)
    for _ in range(patches):
        H = np.fft.rfft(rng.normal(size=N)) * (1 + (k * body) ** 2) ** -.33 * np.exp(-(k * fine) ** 2) * (k > 15); h = np.fft.irfft(H, N); h /= h.std()
        y = np.interp(x * rng.uniform(.93, 1.07), np.arange(N) * dx, h); y = np.logaddexp(0, 1.6 * (1 + .75 * y)) / 1.6   # faces that lift off carry no load
        o.append(resample_poly(y * (sp ** .55), 1, up)[:n] * load[:n])
    return o
