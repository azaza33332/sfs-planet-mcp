pass


class Binding:
    pass

    __slots__ = ("kind", "get", "set")

    def __init__(self, kind, getter, setter):
        self.kind = kind
        self.get = getter
        self.set = setter


class StateView:
    pass

    def __init__(self, bindings):
        self._b = bindings

    def __getitem__(self, key):
        return self._b[key].get()

    def get(self, key, default=None):
        b = self._b.get(key)
        return default if b is None else b.get()

    def set(self, key, value):
        self._b[key].set(value)

    def __contains__(self, key):
        return key in self._b

    def keys(self):
        return self._b.keys()

    def items(self):
        return ((k, b.get()) for k, b in self._b.items())

    def snapshot(self):
        return {k: b.get() for k, b in self._b.items()}

    def apply(self, mapping):
        for k, v in mapping.items():
            self.set(k, v)


class DictState:
    pass

    def __init__(self, data=None):
        self._d = dict(data or {})

    def __getitem__(self, key):
        return self._d[key]

    def get(self, key, default=None):
        return self._d.get(key, default)

    def set(self, key, value):
        self._d[key] = value

    def __contains__(self, key):
        return key in self._d

    def keys(self):
        return self._d.keys()

    def items(self):
        return self._d.items()

    def snapshot(self):
        return dict(self._d)

    def apply(self, mapping):
        self._d.update(mapping)
