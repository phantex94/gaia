"""Composition root. Only the shipped offline adapter is enabled."""
from mock_env import MockAdapter

def registry(root):
    return {"mock": MockAdapter(root)}
