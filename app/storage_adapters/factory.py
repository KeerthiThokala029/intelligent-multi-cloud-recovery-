
from app.storage_adapters.azure_adapter import AzureBlobAdapter
from app.storage_adapters.s3_adapter import S3Adapter


def get_storage_adapter(cloud_name: str):
    """
    Return the storage adapter associated with a logical cloud.

    Cloud A -> Azure Blob Storage
    Cloud B -> AWS S3
    """
    if cloud_name == "Cloud A":
        return AzureBlobAdapter()

    if cloud_name == "Cloud B":
        return S3Adapter()

    raise ValueError(
        f"Unsupported cloud name: {cloud_name}. "
        "Expected 'Cloud A' or 'Cloud B'."
    )
