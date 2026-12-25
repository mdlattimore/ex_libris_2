from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


class ISBNLookupViewTest(TestCase):
    @override_settings(STORAGES={
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    @patch("catalog.views.isbn_lookup.perform_isbn_lookup")
    def test_lookup_returns_result(self, mock_lookup):
        self.client.force_login(get_user_model().objects.create_user(username="reader"))
        mock_lookup.return_value = {"result": {"title": "The Silmarillion"}}

        response = self.client.post(reverse("isbn_lookup"), {"isbn": "9780063396197"})

        self.assertContains(response, "The Silmarillion")
        mock_lookup.assert_called_once_with("9780063396197")
