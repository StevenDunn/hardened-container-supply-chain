"""Build-time feature flags.

CANARY_FAULT_INJECTION_ENABLED is False in all standard builds and is flipped
to True ONLY at Docker image build time when explicitly building a canary
fault-injection demonstration artifact.
"""

CANARY_FAULT_INJECTION_ENABLED: bool = False
