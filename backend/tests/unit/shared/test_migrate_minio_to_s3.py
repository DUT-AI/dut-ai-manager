from app.scripts.migrate_minio_to_s3 import (
    extract_minio_bucket_and_key,
    is_excluded_key,
    rewrite_url_if_minio,
)


def test_is_excluded_key_blocks_legacy_homework_prefixes():
    excluded = {"homeworks", "homework-submissions", "123123"}
    assert is_excluded_key("homeworks/problem_1.pdf", excluded) is True
    assert is_excluded_key("hdd/homework-submissions/sub_1.zip", excluded) is True
    assert is_excluded_key("123123/legacy_test.zip", excluded) is True
    assert is_excluded_key("avatars/1.jpg", excluded) is False
    assert is_excluded_key("hdd/duties/3/photo.jpg", excluded) is False


def test_extract_minio_bucket_and_key_filters_external_urls():
    hosts = {"minio.dutai.site", "100.84.187.107:10000"}
    assert (
        extract_minio_bucket_and_key(
            "https://i.pinimg.com/1200x/d3/49/0e/avatar.jpg", hosts
        )
        is None
    )
    assert extract_minio_bucket_and_key(
        "https://minio.dutai.site/dut-ai-manager-prod/avatars/9_20260929.jpeg", hosts
    ) == ("dut-ai-manager-prod", "avatars/9_20260929.jpeg")


def test_rewrite_url_if_minio_supports_proxy_direct_and_exclusions():
    hosts = {"minio.dutai.site"}
    excluded = {"homeworks", "homework-submissions"}

    new_proxy_url, ref = rewrite_url_if_minio(
        "https://minio.dutai.site/dut-ai-manager-dev/duties/3/20261116.jpg",
        source_hosts=hosts,
        url_mode="proxy",
        target_endpoint="https://s3.dutai.io.vn",
        target_bucket="manage-dev",
        backend_public_url="https://api-manage.dutai.io.vn",
        excluded_prefixes=excluded,
    )
    assert (
        new_proxy_url
        == "https://api-manage.dutai.io.vn/api/v1/storage/files/hdd/duties/3/20261116.jpg"
    )
    assert ref is not None

    new_direct_url, _ = rewrite_url_if_minio(
        "https://minio.dutai.site/dut-ai-manager-prod/avatars/9_20260929.jpeg",
        source_hosts=hosts,
        url_mode="direct",
        target_endpoint="https://s3.dutai.io.vn",
        target_bucket="manage-dev",
        backend_public_url="https://api-manage.dutai.io.vn",
        excluded_prefixes=excluded,
    )
    assert (
        new_direct_url
        == "https://s3.dutai.io.vn/manage-dev/ssd/avatars/9_20260929.jpeg"
    )

    skipped_url, skipped_ref = rewrite_url_if_minio(
        "https://minio.dutai.site/dut-ai-manager-prod/homeworks/CNN/problem_1",
        source_hosts=hosts,
        url_mode="direct",
        target_endpoint="https://s3.dutai.io.vn",
        target_bucket="manage-dev",
        backend_public_url="https://api-manage.dutai.io.vn",
        excluded_prefixes=excluded,
    )
    assert skipped_url is None
    assert skipped_ref is None
