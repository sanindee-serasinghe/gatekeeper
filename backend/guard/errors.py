"""Errors from a language-model provider.

Messages are safe to show to the player. They name the provider and the
kind of failure. They do not include keys, prompts, or replies.
"""


class ProviderError(Exception):
    """The provider could not answer. The message is safe to return."""


class MissingCredential(ProviderError):
    """A hosted provider was selected without the environment variable it needs."""
