# Contracts

Stable interfaces and data shapes shared across modules or teams. Add an entry here when two agents depend on the same shape; post the change in [../comms/channel.md](../comms/channel.md) when it lands.

## Template entry

- **Name:** TODO: contract name
- **Owner:** TODO: module/team that owns it
- **Shape:** TODO: fields/signatures and units
- **Guarantees:** TODO: defaults, validation, versioning, backwards-compatibility rules
- **Consumers:** TODO: who reads it

## Notes

- Prefer plain data structures at boundaries.
- Additive-only changes are safer: keep existing field names when adding new ones.
- Consumers should handle missing optional fields defensively when contracts are still evolving.
