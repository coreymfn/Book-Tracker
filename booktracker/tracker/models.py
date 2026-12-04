from django.db import models
from django.conf import settings
# Create your models here.

COLORS = [(0, "Violet"), (1, "Pink"), (2, "Orange"), (3, "Blue"), (4, "Green"), (5, "Gold")]

class Book(models.Model):
    """One shared record per book. Whoever adds it first owns the title and cover."""
    title = models.CharField(max_length=255)
    cover = models.ImageField(upload_to="covers/", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_books"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    @property
    def cover_url(self):
        return self.cover.url if self.cover else ""

class BookGroup(models.Model):
    """A group a user makes themselves, like "Summer reads"."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="book_groups")
    name = models.CharField(max_length=60)

    class Meta:
        unique_together = ("user", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class LibraryEntry(models.Model):
    """A book in one person's library. Only their own progress, link and groups live here."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entries")
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="entries")
    url = models.URLField(blank=True)
    current_chapter = models.PositiveIntegerField(null=True, blank=True)
    total_chapters = models.PositiveIntegerField(null=True, blank=True)
    groups = models.ManyToManyField(BookGroup, blank=True, related_name="entries")
    is_public = models.BooleanField(default=True)  # show this book on the owner's profile
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "book")
        ordering = ["-updated_at"]
        verbose_name_plural = "library entries"

    def __str__(self):
        return f"{self.user} - {self.book}"

    @property
    def progress(self):
        if self.total_chapters:
            return min(100, round(100 * (self.current_chapter or 0) / self.total_chapters))
        return None
    
    @property
    def finished(self):
        return bool(self.total_chapters) and (self.current_chapter or 0) >= self.total_chapters


class Review(models.Model):
    """A rating and review. Separate from the library, so rating never adds a book to anyone's shelf."""
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        choices=[(i, f"{i} star{'s' if i > 1 else ''}") for i in range(1, 6)]
    )
    text = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("book", "user")
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.user} rated {self.book} {self.rating}"


class Comment(models.Model):
    """A comment on a book's Community page."""
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Profile(models.Model):
    LIB_SIZES = [("s", "Small"), ("m", "Medium"), ("l", "Large")]
    LIB_SORTS = [("recent", "Recently updated"), ("title", "Title A to Z"),
                 ("rating", "My rating"), ("progress", "Progress")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField(max_length=60, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    bio = models.TextField(max_length=500, blank=True)
    favorite_genre = models.CharField(max_length=60, blank=True)
    color = models.PositiveSmallIntegerField(choices=COLORS, default=0)

    # how this person's library looks
    library_title = models.CharField(max_length=60, blank=True)
    library_tagline = models.CharField(max_length=120, blank=True)
    library_color = models.PositiveSmallIntegerField(choices=COLORS, default=0)
    library_size = models.CharField(max_length=1, choices=LIB_SIZES, default="s")
    library_sort = models.CharField(max_length=10, choices=LIB_SORTS, default="recent")

    def __str__(self):
        return self.name

    @property
    def name(self):
        return self.display_name or self.user.username


class Post(models.Model):
    """A discussion started on the Community page, not tied to any one book."""
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts")
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Reply(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="post_replies")
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "replies"