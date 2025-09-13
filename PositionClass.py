import  math
import  json

class Position:
    def __init__(self, x: float, y: float):
        self._x = x
        self._y = y

    def distance(self, other: "Position") -> float:
        """
        function to calculate the distance between two different positions
        :param other: other position
        :type other: "Position"
        :return: the distance
        :rtype: float
        """
        dx = self._x - other._x
        dy = self._y - other._y
        return math.sqrt(dx * dx + dy * dy)

    def __str__(self) -> str:
        """
        function to represent a position as a str with x and y key values with json format
        :return: the string representing the object
        :rtype: str
        """
        return json.dumps({"x": self._x, "y": self._y})

    @property
    def x(self):
        return self._x

    @property
    def y(self):
        return self._y

    def set_x(self,value: float) -> None:
        if not isinstance(value,float):
            raise ValueError("Must be an integer")
        self._x = value

    def set_y(self,value: float) -> None:
        if not isinstance(value,float):
            raise ValueError("Must be an integer")
        self._y = value

    def copy(self) -> "Position":
        """
        function to create a copy of the object
        :return: the copy
        :rtype: Position
        """
        return Position(self._x,self._y)


def parse_json_into_position_class(json_string: str) -> Position:
    """
    function to parse json string into a position class object
    :param json_string: the json string
    :type json_string: str
    :return: the new position object
    :rtype: Position
    """
    json_dict = json.loads(json_string)
    return Position(json_dict["x"],json_dict["y"])