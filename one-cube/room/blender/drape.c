// Cloth for the bed: position-based dynamics with small steps (XPBD), for stuffed bags and single sheets.
// Blender's own solver needs minutes for a duvet that touches itself; this one needs seconds. drape.py builds and calls it.
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { double x, y, z; } V;
static V sub(V a, V b) { V r = {a.x - b.x, a.y - b.y, a.z - b.z}; return r; }
static V add(V a, V b, double k) { V r = {a.x + b.x * k, a.y + b.y * k, a.z + b.z * k}; return r; }
static double dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { V r = {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; return r; }
static double cl(double x, double a, double b) { return x < a ? a : x > b ? b : x; }

// Closest point of a triangle
static V near3(V p, V a, V b, V c) {
  V ab = sub(b, a), ac = sub(c, a), ap = sub(p, a); double d1 = dot(ab, ap), d2 = dot(ac, ap); if (d1 <= 0 && d2 <= 0) return a;
  V bp = sub(p, b); double d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return b;
  double vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) return add(a, ab, d1 / (d1 - d3));
  V cp = sub(p, c); double d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) return c;
  double vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) return add(a, ac, d2 / (d2 - d6));
  double va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return add(b, sub(c, b), (d4 - d3) / (d4 - d3 + d5 - d6));
  double k = 1 / (va + vb + vc); return add(add(a, ab, vb * k), ac, vc * k);
}

// Buckets by place
#define HN 262144
typedef struct { double s; int *head, *next, *item, n, cap; } Hash;
static void hinit(Hash *h, double s) { h->s = s; h->head = malloc(HN * sizeof(int)); h->n = 0; h->cap = 1024; h->next = malloc(h->cap * sizeof(int)); h->item = malloc(h->cap * sizeof(int)); memset(h->head, -1, HN * sizeof(int)); }
static void hfree(Hash *h) { free(h->head); free(h->next); free(h->item); }
static unsigned key(int i, int j, int k) { return ((unsigned)(i * 73856093) ^ (unsigned)(j * 19349663) ^ (unsigned)(k * 83492791)) & (HN - 1); }
static void put(Hash *h, unsigned q, int it) { if (h->n == h->cap) { h->cap *= 2; h->next = realloc(h->next, h->cap * sizeof(int)); h->item = realloc(h->item, h->cap * sizeof(int)); } h->item[h->n] = it; h->next[h->n] = h->head[q]; h->head[q] = h->n++; }

// P: step, steps, gravity, air drag, friction, pressure, thickness on others, self distance, cloth on cloth friction, grow from, grow steps, calm (last part slows down)
void drape(int n, V *x, double *w, int ne, int *e, double *rest, double *comp, int nq, int *q, int np, int *pr, double *tmin, double *tmax,
           int nb, double *box, int nt, V *tv, double *pat, double *P) {
  double dt = P[0], g = P[2], drag = P[3], mu = P[4], press = P[5], thick = P[6], sd = P[7], smu = P[8]; int steps = (int)P[1], every = 6;
  V *v = calloc(n, sizeof(V)), *o = malloc(n * sizeof(V)), *nn = malloc(n * sizeof(V)); double *ar = malloc(n * sizeof(double)); double a0 = 0;
  Hash T; hinit(&T, .04); V *tn = malloc(sizeof(V) * (nt + 1));
  for (int t = 0; t < nt; t++) {
    V a = tv[t * 3], b = tv[t * 3 + 1], c = tv[t * 3 + 2], m = cross(sub(b, a), sub(c, a)); double l = sqrt(dot(m, m)) + 1e-18; tn[t] = add((V){0, 0, 0}, m, 1 / l); double r = .045;
    int lo[3], hi[3]; double A[3][3] = {{a.x, a.y, a.z}, {b.x, b.y, b.z}, {c.x, c.y, c.z}};
    for (int k = 0; k < 3; k++) { lo[k] = (int)floor((fmin(A[0][k], fmin(A[1][k], A[2][k])) - r) / T.s); hi[k] = (int)floor((fmax(A[0][k], fmax(A[1][k], A[2][k])) + r) / T.s); }
    for (int i = lo[0]; i <= hi[0]; i++) for (int j = lo[1]; j <= hi[1]; j++) for (int k = lo[2]; k <= hi[2]; k++) put(&T, key(i, j, k), t);
  }
  int *cn = 0, nc = 0, capc = 1 << 16; cn = malloc(capc * 2 * sizeof(int)); double *cd = malloc(capc * sizeof(double));
  for (int i = 0; i < nq; i++) { V m = cross(sub(x[q[i * 4 + 2]], x[q[i * 4]]), sub(x[q[i * 4 + 3]], x[q[i * 4 + 1]])); a0 += .5 * sqrt(dot(m, m)); }
  a0 /= n;
  for (int s = 0; s < steps; s++) {
    double f = (double)s / steps, grow = P[10] > 0 ? P[9] + (1 - P[9]) * cl(s / P[10], 0, 1) : 1, dr = drag + (f > P[11] ? (f - P[11]) / (1 - P[11]) * 40 : 0), k = exp(-dr * dt);
    if (press > 0) {
      memset(nn, 0, n * sizeof(V));
      for (int i = 0; i < nq; i++) { int *a = q + i * 4; V m = cross(sub(x[a[2]], x[a[0]]), sub(x[a[3]], x[a[1]])); for (int j = 0; j < 4; j++) nn[a[j]] = add(nn[a[j]], m, .125); }
    }
    for (int i = 0; i < n; i++) {
      o[i] = x[i]; if (w[i] == 0) continue;
      v[i].z -= g * dt; if (press > 0) v[i] = add(v[i], nn[i], press / a0 * dt);
      v[i] = add((V){0, 0, 0}, v[i], k); double sp = sqrt(dot(v[i], v[i])); if (sp > 2.5) v[i] = add((V){0, 0, 0}, v[i], 2.5 / sp);
      x[i] = add(x[i], v[i], dt);
    }
    if (sd > 0 && s % every == 0) {
      Hash H; hinit(&H, sd * 1.5); double r = sd * 1.35; nc = 0;
      for (int i = 0; i < n; i++) {
        int a = (int)floor(x[i].x / H.s), b = (int)floor(x[i].y / H.s), c = (int)floor(x[i].z / H.s); unsigned seen[27]; int ns = 0;
        for (int d = 0; d < 27; d++) {
          unsigned u = key(a + d % 3 - 1, b + d / 3 % 3 - 1, c + d / 9 - 1); int dup = 0; for (int z = 0; z < ns; z++) dup |= seen[z] == u; if (dup) continue; seen[ns++] = u;
          for (int h = H.head[u]; h >= 0; h = H.next[h]) {
            int j = H.item[h]; V m = sub(x[i], x[j]); if (dot(m, m) > r * r) continue;
            double *A = pat + i * 4, *B = pat + j * 4, du = hypot(A[0] - B[0], A[1] - B[1]); if (A[2] != B[2]) du = fmax(du, A[3] + B[3]);
            double lim = fmin(sd, .72 * du); if (lim < sd * .3) continue;
            if (nc == capc) { capc *= 2; cn = realloc(cn, capc * 2 * sizeof(int)); cd = realloc(cd, capc * sizeof(double)); }
            cn[nc * 2] = i; cn[nc * 2 + 1] = j; cd[nc++] = lim;
          }
        }
        put(&H, key(a, b, c), i);
      }
      hfree(&H);
    }
    for (int z = 0; z < ne; z++) {
      int i = s & 1 ? ne - 1 - z : z, a = e[i * 2], b = e[i * 2 + 1]; double W = w[a] + w[b]; if (W == 0) continue;
      V d = sub(x[a], x[b]); double l = sqrt(dot(d, d)) + 1e-12, C = l - rest[i] * grow, m = -C / (W + comp[i] / (dt * dt)) / l;
      x[a] = add(x[a], d, w[a] * m); x[b] = add(x[b], d, -w[b] * m);
    }
    for (int i = 0; i < np; i++) {
      int a = pr[i * 2], b = pr[i * 2 + 1]; V d = sub(x[a], x[b]); double l = sqrt(dot(d, d)) + 1e-12, to = cl(l, tmin[i], tmax[i]); if (to == l) continue;
      double m = -(l - to) / l * .25; x[a] = add(x[a], d, m); x[b] = add(x[b], d, -m);
    }
    for (int i = 0; i < nc; i++) {
      int a = cn[i * 2], b = cn[i * 2 + 1]; V d = sub(x[a], x[b]); double l2 = dot(d, d); if (l2 >= cd[i] * cd[i]) continue;
      double W = w[a] + w[b]; if (W == 0) continue; double l = sqrt(l2) + 1e-9, m = (cd[i] - l) / l / W; x[a] = add(x[a], d, w[a] * m); x[b] = add(x[b], d, -w[b] * m);
      V r = sub(sub(x[a], o[a]), sub(x[b], o[b])); r = add(r, d, -dot(r, d) / (l2 + 1e-12)); double rl = sqrt(dot(r, r)) + 1e-12, c = fmin(1, smu * (cd[i] - l) / rl) / W; x[a] = add(x[a], r, -c * w[a]); x[b] = add(x[b], r, c * w[b]);
    }
    for (int i = 0; i < n; i++) {
      if (w[i] == 0) continue;
      for (int b = 0; b < nb; b++) {     // rounded boxes: centre, half size, radius
        double *B = box + b * 7, r = B[6], p[3] = {x[i].x - B[0], x[i].y - B[1], x[i].z - B[2]}, d[3], m = 0, in = -1e9; int ax = 0;
        for (int k = 0; k < 3; k++) { d[k] = fabs(p[k]) - (B[3 + k] - r); if (d[k] > in) in = d[k], ax = k; if (d[k] > 0) m += d[k] * d[k]; }
        m = sqrt(m); double sdist = (in > 0 ? m : in) - r, pen = thick - sdist; if (pen <= 0) continue; double nr[3] = {0, 0, 0};
        if (in > 0) { for (int k = 0; k < 3; k++) nr[k] = d[k] > 0 ? copysign(d[k] / m, p[k]) : 0; } else nr[ax] = copysign(1, p[ax]);
        V N = {nr[0], nr[1], nr[2]}; x[i] = add(x[i], N, pen); V t = sub(x[i], o[i]); t = add(t, N, -dot(t, N)); double tl = sqrt(dot(t, t)) + 1e-12; x[i] = add(x[i], t, -fmin(1, mu * pen / tl));
      }
      if (nt) {
        unsigned u = key((int)floor(x[i].x / T.s), (int)floor(x[i].y / T.s), (int)floor(x[i].z / T.s)); double best = 1e9; V bp = {0, 0, 0}; int bt = -1;
        for (int h = T.head[u]; h >= 0; h = T.next[h]) { int t = T.item[h]; V c = near3(x[i], tv[t * 3], tv[t * 3 + 1], tv[t * 3 + 2]), d = sub(x[i], c); double l = dot(d, d) - 1e-9 * fabs(dot(d, tn[t])); if (l < best) best = l, bt = t, bp = c; }
        if (bt >= 0 && best < .045 * .045) {
          V N = tn[bt]; double pen = thick - dot(sub(x[i], bp), N); if (pen > 0) { pen = fmin(pen, .010); x[i] = add(x[i], N, pen); V t = sub(x[i], o[i]); t = add(t, N, -dot(t, N)); double tl = sqrt(dot(t, t)) + 1e-12; x[i] = add(x[i], t, -fmin(1, mu * 1.5 * pen / tl)); }
        }
      }
      v[i] = add((V){0, 0, 0}, sub(x[i], o[i]), 1 / dt);
    }
  }
  hfree(&T); free(tn); free(v); free(o); free(nn); free(ar); free(cn); free(cd);
}
