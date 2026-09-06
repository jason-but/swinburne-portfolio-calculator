"""
Provides the BulletList class. A rich renderable that can be used to render a Bullet Point list
"""
# Import System Libraries
from rich.tree import Tree


class BulletList(Tree):
    """
    Rich Renderable to render a Bullet Point list
    """
    # TREE_GUIDES is a list of three Tuples, each tuple corresponds to the characters to use respectively for tree styles of: Normal, Bold, Double
    # Each tuple consists of four strings, default for Tree(normal style) below to make it easy to see how this works
    # ('    ', '│   ', '├── ', '└── ')
    TREE_GUIDES = [('   ', '   ', ' ✳️ ', ' ✳️ '), ('   ', '   ', ' ✳️ ', ' ✳️ '), ('   ', '   ', ' ✳️ ', ' ✳️ ')]
    """Overload the tree branch characters from Tree to create a bullet list"""

    def __init__(self, label: str = '', **kwargs):
        """
        Simple modification to Tree to change the tree branch characters to look like a bullet list, auto set/hide the root based on the label

        :param label: The string to display as the root of the Bullet Point list
        """
        kwargs.setdefault('hide_root', not label)

        super().__init__(label, **kwargs)
