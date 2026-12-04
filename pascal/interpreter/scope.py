class Scope:

    def __init__(self, parent: "Scope | None" = None) -> None:
        self.parent = parent
        self.values: dict[str, int | float] = {}

    def resolve(self, name: str) -> "Scope | None":
        if name in self.values:
            return self
        if self.parent is not None:
            return self.parent.resolve(name)
        return None

    def get(self, name: str) -> int | float:
        owner = self.resolve(name)
        if owner is None:
            raise KeyError(name)
        return owner.values[name]

    def set(self, name: str, value: int | float) -> None:
        owner = self.resolve(name)
        if owner is not None:
            owner.values[name] = value
        else:
            self.values[name] = value
