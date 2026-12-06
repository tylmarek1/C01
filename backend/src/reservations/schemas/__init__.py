"""Pydantic request/response schemas for the HTTP API, one module per feature area.

`*Create`/`*Update` classes validate request bodies (shape and per-field
limits only — business rules live in the services, BR-xx); `*Out` classes
are response models, most built straight from ORM rows via
`from_attributes`.
"""
