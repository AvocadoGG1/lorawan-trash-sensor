/* A* path search for router.py, same algorithm as the Python fallback.
 *
 * Build (done automatically by router.py when gcc is on the PATH):
 *   gcc -O2 -shared -static-libgcc -o build/astar.dll astar.c
 *
 * State = (layer, i, j, heading). Heading 8 means "no heading yet" (start
 * cells and cells entered through a via).
 */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>

typedef struct { float f; float g; int32_t k; } node_t;

static node_t *heap;
static int heap_n, heap_cap;

static int heap_push(float f, float g, int32_t k)
{
    if (heap_n == heap_cap) {
        int cap = heap_cap ? heap_cap * 2 : 1 << 16;
        node_t *h = (node_t *)realloc(heap, (size_t)cap * sizeof(node_t));
        if (!h) return 0;
        heap = h;
        heap_cap = cap;
    }
    int i = heap_n++;
    while (i > 0) {
        int p = (i - 1) / 2;
        if (heap[p].f <= f) break;
        heap[i] = heap[p];
        i = p;
    }
    heap[i].f = f; heap[i].g = g; heap[i].k = k;
    return 1;
}

static node_t heap_pop(void)
{
    node_t top = heap[0];
    node_t last = heap[--heap_n];
    int i = 0;
    for (;;) {
        int c = 2 * i + 1;
        if (c >= heap_n) break;
        if (c + 1 < heap_n && heap[c + 1].f < heap[c].f) c++;
        if (last.f <= heap[c].f) break;
        heap[i] = heap[c];
        i = c;
    }
    heap[i] = last;
    return top;
}

static const int DI[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DJ[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const float TURN[3] = {0.0f, 0.7f, 3.0f};

static float hfun(int i, int j, const int32_t *tpts, int ntpts, float weight)
{
    float best = 1e30f;
    if (ntpts <= 0) return 0.0f;
    for (int t = 0; t < ntpts; t++) {
        int a = abs(i - tpts[2 * t]), b = abs(j - tpts[2 * t + 1]);
        float v = (float)(a + b) - 0.5857864f * (float)(a < b ? a : b);
        if (v < best) best = v;
    }
    return best * weight;
}

/* Returns the number of cells written to `out` (layer, i, j triples, source
 * first), -1 when there is no path, -2 when `out` is too small, -3 on
 * allocation failure. */
int route_astar(const uint8_t *pas, const uint8_t *viaok, const uint8_t *tflag,
                const float *cellcost, int nx, int ny,
                const int32_t *src, int nsrc, const int32_t *tpts, int ntpts,
                int i_lo, int i_hi, int j_lo, int j_hi,
                float cost_l0, float cost_l1, float via_cost, float weight,
                float max_cost, int max_pops, int32_t *out, int out_cap)
{
    size_t ncell = (size_t)2 * nx * ny, nstate = ncell * 9;
    float *best = (float *)malloc(nstate * sizeof(float));
    int32_t *parent = (int32_t *)malloc(nstate * sizeof(int32_t));
    int result = -1;
    if (!best || !parent) { free(best); free(parent); return -3; }
    for (size_t n = 0; n < nstate; n++) { best[n] = 1e30f; parent[n] = -1; }
    heap_n = 0;
    for (int s = 0; s < nsrc; s++) {
        int l = src[3 * s], i = src[3 * s + 1], j = src[3 * s + 2];
        if (i < i_lo || i > i_hi || j < j_lo || j > j_hi) continue;
        int32_t k = ((l * nx + i) * ny + j) * 9 + 8;
        if (best[k] > 0.0f) {
            best[k] = 0.0f;
            if (!heap_push(hfun(i, j, tpts, ntpts, weight), 0.0f, k)) { result = -3; goto done; }
        }
    }
    int pops = 0;
    int32_t found = -1;
    while (heap_n > 0) {
        node_t n = heap_pop();
        if (n.g > best[n.k]) continue;
        if (++pops > max_pops) break;
        int d = n.k % 9;
        int c = n.k / 9;
        int j = c % ny;
        int i = (c / ny) % nx;
        int l = c / ny / nx;
        if (tflag[c]) { found = n.k; break; }
        if (max_cost > 0.0f && n.g > max_cost) continue;
        float lc = l ? cost_l1 : cost_l0;
        int base = l * nx;
        for (int nd = 0; nd < 8; nd++) {
            float t = 0.0f;
            if (d != 8) {
                int diff = abs(d - nd);
                if (diff > 4) diff = 8 - diff;
                if (diff > 2) continue;
                t = TURN[diff];
            }
            int ni = i + DI[nd], nj = j + DJ[nd];
            if (ni < i_lo || ni > i_hi || nj < j_lo || nj > j_hi) continue;
            int idx = (base + ni) * ny + nj;
            if (!pas[idx]) continue;
            if ((nd & 1) && !(pas[(base + ni) * ny + j] && pas[(base + i) * ny + nj])) continue;
            float ng = n.g + ((nd & 1) ? 1.41421356f : 1.0f) * lc + t;
            if (cellcost) ng += cellcost[idx];
            int32_t nk = idx * 9 + nd;
            if (ng < best[nk]) {
                best[nk] = ng;
                parent[nk] = n.k;
                if (!heap_push(ng + hfun(ni, nj, tpts, ntpts, weight), ng, nk)) { result = -3; goto done; }
            }
        }
        if (viaok && viaok[i * ny + j]) {
            int idx = ((1 - l) * nx + i) * ny + j;
            if (pas[idx]) {
                float ng = n.g + via_cost;
                int32_t nk = idx * 9 + 8;
                if (ng < best[nk]) {
                    best[nk] = ng;
                    parent[nk] = n.k;
                    if (!heap_push(ng + hfun(i, j, tpts, ntpts, weight), ng, nk)) { result = -3; goto done; }
                }
            }
        }
    }
    if (found >= 0) {
        int count = 0;
        for (int32_t k = found; k >= 0; k = parent[k]) count++;
        if (count > out_cap) { result = -2; goto done; }
        int pos = count;
        for (int32_t k = found; k >= 0; k = parent[k]) {
            int c = k / 9;
            pos--;
            out[3 * pos] = c / ny / nx;
            out[3 * pos + 1] = (c / ny) % nx;
            out[3 * pos + 2] = c % ny;
        }
        result = count;
    }
done:
    free(best);
    free(parent);
    return result;
}
