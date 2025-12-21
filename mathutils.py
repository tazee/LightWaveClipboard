import math
#from typing import Iterable, Sequence


# =====================================================
# Vector
# =====================================================

class Vector:
    __slots__ = ("_v",)

    def __init__(self, seq=(0.0, 0.0, 0.0)):
        self._v = [float(x) for x in seq]

    def copy(self):
        return Vector(self._v)

    def __len__(self):
        return len(self._v)

    def __iter__(self):
        return iter(self._v)

    def __getitem__(self, i):
        return self._v[i]

    def __setitem__(self, i, v):
        self._v[i] = float(v)

    def __repr__(self):
        return "Vector({})".format(tuple(self._v))

    # ---- operators ----

    def __add__(self, o):
        return Vector(a + b for a, b in zip(self._v, o._v))

    def __sub__(self, o):
        return Vector(a - b for a, b in zip(self._v, o._v))

    def __mul__(self, s):
        if isinstance(s, (int, float)):
            return Vector(v * s for v in self._v)
        raise TypeError("Vector * supports scalar only")

    __rmul__ = __mul__

    def __matmul__(self, o):
        # Blender: Vector @ Vector = dot
        if isinstance(o, Vector):
            return self.dot(o)
        raise TypeError("Vector @ supports Vector only")

    # ---- mathutils-like ----class Vector(object):

    @property
    def x(self):
        return self._v[0]

    @x.setter
    def x(self, value):
        self._v[0] = float(value)

    @property
    def y(self):
        return self._v[1]

    @y.setter
    def y(self, value):
        self._v[1] = float(value)

    @property
    def z(self):
        if len(self._v) < 3:
            raise AttributeError("Vector has no z component")
        return self._v[2]

    @z.setter
    def z(self, value):
        if len(self._v) < 3:
            raise AttributeError("Vector has no z component")
        self._v[2] = float(value)

    @property
    def w(self):
        if len(self._v) < 4:
            raise AttributeError("Vector has no w component")
        return self._v[3]

    @w.setter
    def w(self, value):
        if len(self._v) < 4:
            raise AttributeError("Vector has no w component")
        self._v[3] = float(value)

    @property
    def length_squared(self):
        return sum(v * v for v in self._v)

    @property
    def length(self):
        return math.sqrt(self.length_squared)

    def normalize(self):
        l = self.length
        if l != 0.0:
            for i in range(len(self._v)):
                self._v[i] /= l
        return self

    def normalized(self):
        return self.copy().normalize()

    def dot(self, o):
        return sum(a * b for a, b in zip(self._v, o._v))

    def cross(self, o):
        x1, y1, z1 = self._v
        x2, y2, z2 = o._v
        return Vector((
            y1 * z2 - z1 * y2,
            z1 * x2 - x1 * z2,
            x1 * y2 - y1 * x2,
        ))


# =====================================================
# Matrix
# =====================================================

class Matrix:
    __slots__ = ("_m",)

    def __init__(self, rows):
        self._m = [[float(c) for c in r] for r in rows]

    # ---- constructors ----

    @staticmethod
    def Identity(size=4):
        return Matrix([[1.0 if i == j else 0.0 for j in range(size)] for i in range(size)])

    # ---- protocol ----

    def copy(self):
        return Matrix(self._m)

    def __len__(self):
        return len(self._m)

    def __getitem__(self, i):
        return self._m[i]

    def __repr__(self):
        return "Matrix([\n  " + ",\n  ".join(str(tuple(r)) for r in self._m) + "\n])"

    # ---- mathutils-like ----

    def to_3x3(self):
        if len(self._m) >= 3:
            return Matrix([row[:3] for row in self._m[:3]])
        raise ValueError("Matrix too small for to_3x3")

    def to_4x4(self):
        if len(self._m) == 4:
            return self.copy()
        if len(self._m) == 3:
            m = Matrix.Identity(4)._m
            for i in range(3):
                for j in range(3):
                    m[i][j] = self._m[i][j]
            return Matrix(m)
        raise ValueError("Unsupported matrix size")

    def transposed(self):
        size = len(self._m)
        return Matrix([[self._m[j][i] for j in range(size)] for i in range(size)])

    # ---- multiplication ----

    def __matmul__(self, o):
        # Matrix @ Matrix
        if isinstance(o, Matrix):
            n = len(self._m)
            res = [[0.0] * n for _ in range(n)]
            for i in range(n):
                for j in range(n):
                    for k in range(n):
                        res[i][j] += self._m[i][k] * o._m[k][j]
            return Matrix(res)

        # Matrix @ Vector
        if isinstance(o, Vector):
            v = list(o._v)
            if len(v) == 3:
                v.append(1.0)
            r = [
                sum(self._m[i][j] * v[j] for j in range(4))
                for i in range(4)
            ]
            return Vector(r[:3])

        raise TypeError("Matrix @ supports Matrix or Vector")

    # ---- inversion ----

    def inverted(self):
        size = len(self._m)
        if size != 4:
            raise NotImplementedError("Only 4x4 inversion supported")

        m = [row[:] for row in self._m]
        inv = Matrix.Identity(4)._m

        for i in range(4):
            pivot = m[i][i]
            if abs(pivot) < 1e-12:
                raise ValueError("Matrix is singular")

            inv_p = 1.0 / pivot
            for j in range(4):
                m[i][j] *= inv_p
                inv[i][j] *= inv_p

            for r in range(4):
                if r == i:
                    continue
                f = m[r][i]
                for c in range(4):
                    m[r][c] -= f * m[i][c]
                    inv[r][c] -= f * inv[i][c]

        return Matrix(inv)

    # ---- conversion to Quaternion ----
    def to_quaternion(self):
        # Blender compatible:
        if len(self._m) == 4:
            m = self.to_3x3()._m
        elif len(self._m) == 3:
            m = self._m
        else:
            raise ValueError("Matrix size must be 3x3 or 4x4")

        m00, m01, m02 = m[0]
        m10, m11, m12 = m[1]
        m20, m21, m22 = m[2]

        trace = m00 + m11 + m22

        if trace > 0.0:
            s = math.sqrt(trace + 1.0) * 2.0
            w = 0.25 * s
            x = (m21 - m12) / s
            y = (m02 - m20) / s
            z = (m10 - m01) / s
        elif m00 > m11 and m00 > m22:
            s = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
            w = (m21 - m12) / s
            x = 0.25 * s
            y = (m01 + m10) / s
            z = (m02 + m20) / s
        elif m11 > m22:
            s = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
            w = (m02 - m20) / s
            x = (m01 + m10) / s
            y = 0.25 * s
            z = (m12 + m21) / s
        else:
            s = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
            w = (m10 - m01) / s
            x = (m02 + m20) / s
            y = (m12 + m21) / s
            z = 0.25 * s

        return Quaternion((w, x, y, z)).normalized()



# =====================================================
# Quaternion
# =====================================================

class Quaternion:
    __slots__ = ("w", "x", "y", "z")

    def __init__(self, seq=(1.0, 0.0, 0.0, 0.0)):
        self.w, self.x, self.y, self.z = map(float, seq)

    def copy(self):
        return Quaternion((self.w, self.x, self.y, self.z))

    def __repr__(self):
        return "Quaternion(({}, {}, {}, {}))".format(self.w, self.x, self.y, self.z)

    # ---- operators ----

    def __matmul__(self, q):
        return Quaternion((
            self.w*q.w - self.x*q.x - self.y*q.y - self.z*q.z,
            self.w*q.x + self.x*q.w + self.y*q.z - self.z*q.y,
            self.w*q.y - self.x*q.z + self.y*q.w + self.z*q.x,
            self.w*q.z + self.x*q.y - self.y*q.x + self.z*q.w,
        ))

    # ---- mathutils-like ----

    def normalize(self):
        l = math.sqrt(self.w*self.w + self.x*self.x + self.y*self.y + self.z*self.z)
        if l != 0.0:
            self.w /= l
            self.x /= l
            self.y /= l
            self.z /= l
        return self

    def normalized(self):
        return self.copy().normalize()

    @staticmethod
    def from_axis_angle(axis, angle):
        # type: (Vector, float) -> Quaternion
        axis = axis.normalized()
        s = math.sin(angle * 0.5)
        return Quaternion((
            math.cos(angle * 0.5),
            axis[0] * s,
            axis[1] * s,
            axis[2] * s,
        ))

    def to_matrix(self):
        # Blender: Quaternion.to_matrix() -> 3x3
        w, x, y, z = self.w, self.x, self.y, self.z
        return Matrix([
            [1 - 2*y*y - 2*z*z, 2*x*y - 2*w*z,     2*x*z + 2*w*y],
            [2*x*y + 2*w*z,     1 - 2*x*x - 2*z*z, 2*y*z - 2*w*x],
            [2*x*z - 2*w*y,     2*y*z + 2*w*x,     1 - 2*x*x - 2*y*y],
        ])
