# catalog/services/images.py (recommended)
from django.db import transaction
from django.db.models import Max

from ..models import AccompanyingMaterialImage, VolumeImage
from ..utils.images.images import process_upload


def ingest_volume_images(*, volume, files, set_first_as_cover: bool = True):
    """
    Creates VolumeImage rows from uploaded files, assigns increasing sort_order,
    and optionally sets volume.cover_image to the first created image.
    """
    if not files:
        return []

    start = (
        VolumeImage.objects.filter(volume=volume).aggregate(m=Max("sort_order")).get("m") or 0
    )

    created = []
    with transaction.atomic():
        for idx, f in enumerate(files, start=1):
            img = VolumeImage(volume=volume, sort_order=start + idx)

            _save_image(img, f)
            created.append(img)

        if set_first_as_cover and created:
            volume.cover_image = created[0]
            volume.save(update_fields=["cover_image"])

    return created


def _save_image(image, upload):
    base, thumb, display, detail = process_upload(upload)
    image.image_thumb.save(f"{base}_thumb.webp", thumb, save=False)
    image.image_display.save(f"{base}_display.webp", display, save=False)
    image.image_detail.save(f"{base}_detail.webp", detail, save=False)
    image.save()


def ingest_material_images(material, files):
    images = []
    try:
        with transaction.atomic():
            last = material.images.aggregate(last=Max("sort_order"))["last"] or 0
            for order, upload in enumerate(files, start=last + 1):
                image = AccompanyingMaterialImage(material=material, sort_order=order)
                images.append(image)
                _save_image(image, upload)
    except Exception:
        # Database rollback cannot undo writes to file storage.
        for image in images:
            delete_material_files(image)
        raise


def delete_material_files(image):
    for field in (image.image_thumb, image.image_display, image.image_detail):
        if field:
            field.delete(save=False)
