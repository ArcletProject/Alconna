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
    print(result)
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
