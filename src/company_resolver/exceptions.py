"""Domain exceptions for company_resolver."""


class CompanyResolverError(Exception):
    """Base class for all package errors."""


class ConfigurationError(CompanyResolverError):
    """Raised when required runtime configuration is missing or invalid."""


class NetworkDownloadError(CompanyResolverError):
    """Raised when a remote source cannot be downloaded reliably."""


class SourceContractError(CompanyResolverError):
    """Raised when an upstream dataset does not satisfy the expected schema contract."""


class TaxonomyMappingError(CompanyResolverError):
    """Raised when industry crosswalks are malformed or a code cannot be mapped."""


class DatabaseError(CompanyResolverError):
    """Raised when SQLite operations fail."""
