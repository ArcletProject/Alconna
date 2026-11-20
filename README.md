![](https://socialify.git.ci/ArcletProject/Alconna/image?description=1&descriptionEditable=A%20High-performance%2C%20Generality%2C%20Humane%20Command%20Line%20Arguments%20Parser%20Library.&font=Inter&forks=1&issues=1&language=1&logo=https%3A%2F%2Farclet.top%2Fimg%2Farclet.png&name=1&owner=1&pattern=Brick%20Wall&stargazers=1&theme=Auto)
<div align="center"> 

# Alconna

</div>

![Alconna](https://img.shields.io/badge/Arclet-Alconna-2564c2.svg)
![latest release](https://img.shields.io/github/release/ArcletProject/Alconna)
[![Licence](https://img.shields.io/github/license/ArcletProject/Alconna)](https://github.com/ArcletProject/Alconna/blob/master/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/arclet-alconna)](https://pypi.org/project/arclet-alconna)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/arclet-alconna)](https://www.python.org/)

[**简体中文**](README.md)|[**English**](README-EN.md)

## 关于

`Alconna` 隶属于 `ArcletProject`, 是一个简单、灵活、高效的命令参数解析器, 并且不局限于解析命令式字符串。

`Alconna` 拥有复杂的解析功能与命令组件，但 一般情况下请当作~~奇妙~~简易的消息链解析器/命令解析器(雾)

## 安装

pip
```bash
pip install --upgrade arclet-alconna
```

## 示例

```python
from arclet.alconna import Command, command, subcommand, arg


@command(help_text="Add an user")
class Add(Command):
    name: str = arg(help_text="The name of the user", trigger="-n|--name")
    age: int = arg(help_text="The age of the user", trigger="--age", default=18)

@command(help_text="Delete an user")
class Delete(Command):
    id: int = arg(help_text="The id of the user", trigger="--id")


class List(Command, help_text="List all users"):
    pass


class User(Command, help_text="User management"):
    action: Add | Delete | List = subcommand()


class Example(Command):
    foo: str
    user: User = subcommand()


if __name__ == '__main__':
    result = Example.parse()
    print(f"foo: {result.foo}")
    match result.user:
        case User():
            match result.user.action:
                case Add(name=name, age=age):
                    print(f"Add user: {name}, age: {age}")
                case Delete(id=id):
                    print(f"Delete user: {id}")
                case List():
                    print("List all users")
```

```bash
$ python example.py abc user add -n Alice
foo: abc
Add user: Alice, age: 18
```


## 讨论

QQ 交流群: [链接](https://jq.qq.com/?_wv=1027&k=PUPOnCSH)


## 许可

Alconna 采用 [MIT](LICENSE) 许可协议

## 鸣谢

[JetBrains](https://www.jetbrains.com/): 为本项目提供 [PyCharm](https://www.jetbrains.com/pycharm/) 等 IDE 的授权<br>
[<img src="https://cdn.jsdelivr.net/gh/Kyomotoi/CDN@master/noting/jetbrains-variant-3.png" width="200"/>](https://www.jetbrains.com/)
