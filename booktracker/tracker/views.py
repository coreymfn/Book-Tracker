from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Avg, Count, F, Prefetch
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import CommentForm, EntryForm, LibraryStyleForm, PostForm, ProfileForm, ReplyForm, ReviewForm
from .models import Book, BookGroup, Comment, LibraryEntry, Post, Profile, Reply, Review

# Create your views here.

User = get_user_model()
SORTS = {
    "top": (F("avg").desc(nulls_last=True), "-count"),
    "popular": ("-count", F("avg").desc(nulls_last=True)),
    "new": ("-created_at",),
}


def get_profile(user):
    return Profile.objects.get_or_create(user=user)[0]

def books_with_stats():
    return Book.objects.annotate(avg=Avg("reviews__rating"), count=Count("reviews"))

def clean_name(text):
    return " ".join(text.split())[:60]

def home(request):
    return redirect("library" if request.user.is_authenticated else "community")

def signup(request):
    if request.user.is_authenticated:
        return redirect("library")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Profile.objects.get_or_create(user=user)
        login(request, user)
        return redirect("library")
    return render(request, "registration/signup.html", {"form": form})

# ---- My library -------------------------------------------------------------

@login_required
def library(request):
    prof = get_profile(request.user)
    sort = request.GET.get("sort")
    if sort not in dict(Profile.LIB_SORTS):
        sort = prof.library_sort

    group_list = request.user.book_groups.annotate(n=Count("entries"))
    entries = request.user.entries.select_related("book").prefetch_related("groups")
    current = None
    gid = request.GET.get("group", "")
    if gid.isdigit():
        current = request.user.book_groups.filter(pk=gid).first()
        if current:
            entries = entries.filter(groups=current)

    entries = list(entries)
    my_ratings = dict(request.user.reviews.values_list("book_id", "rating"))
    for e in entries:
        e.my_rating = my_ratings.get(e.book_id)
    if sort == "title":
        entries.sort(key=lambda e: e.book.title.lower())
    elif sort == "rating":
        entries.sort(key=lambda e: e.my_rating or 0, reverse=True)
    elif sort == "progress":
        entries.sort(key=lambda e: e.progress or 0, reverse=True)

    return render(request, "tracker/library.html", {
        "prof": prof, "entries": entries, "groups": group_list, "current": current,
        "total": request.user.entries.count(), "sort": sort, "sorts": Profile.LIB_SORTS,
        "avg": request.user.reviews.aggregate(a=Avg("rating"))["a"],
        "style_form": LibraryStyleForm(instance=prof),
    })

@login_required
@require_POST
def library_customize(request):
    form = LibraryStyleForm(request.POST, instance=get_profile(request.user))
    if form.is_valid():
        form.save()
        messages.success(request, "Library updated.")
    else:
        messages.error(request, "Those settings didn't save. Try again.")
    return redirect("library")

@login_required
def entry_add(request):
    form = EntryForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Book added to your library and shared on Community.")
        return redirect("library")
    return render(request, "tracker/entry_form.html", {"form": form, "heading": "Add a book", "entry": None})

@login_required
def entry_edit(request, pk):
    entry = get_object_or_404(LibraryEntry.objects.select_related("book__created_by__profile"), pk=pk, user=request.user)
    form = EntryForm(request.POST or None, request.FILES or None, instance=entry, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Changes saved.")
        return redirect("library")
    return render(request, "tracker/entry_form.html", {"form": form, "heading": "Edit book", "entry": entry})

@login_required
def entry_delete(request, pk):
    entry = get_object_or_404(LibraryEntry, pk=pk, user=request.user)
    if request.method == "POST":
        entry.delete()
        messages.success(request, "Book removed from your library.")
        return redirect("library")
    return render(request, "tracker/entry_confirm_delete.html", {"entry": entry})

@login_required
@require_POST
def entry_join(request, pk):
    """Add an existing community book to your own library. Title and cover stay the original ones."""
    book = get_object_or_404(Book, pk=pk)
    _, created = LibraryEntry.objects.get_or_create(user=request.user, book=book)
    if created:
        messages.success(request, "Added to your library. Open it there to set your chapter and link.")
    return redirect("book_detail", pk=pk)

@login_required
@require_POST
def chapter_up(request, pk):
    entry = get_object_or_404(LibraryEntry, pk=pk, user=request.user)
    already_done = entry.finished
    if not already_done:
        entry.current_chapter = (entry.current_chapter or 0) + 1
        entry.save(update_fields=["current_chapter", "updated_at"])

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        label = f"Chapter {entry.current_chapter or 0}" + (f" of {entry.total_chapters}" if entry.total_chapters else "")
        return JsonResponse({"label": label, "progress": entry.progress or 0, "finished": entry.finished})

    if already_done:
        messages.info(request, "You've already read every chapter of this book.")
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
        back = reverse("library")
    return redirect(back)


# ---- Groups -----------------------------------------------------------------

@login_required
def groups(request):
    if request.method == "POST":
        name = clean_name(request.POST.get("name", ""))
        if not name:
            messages.error(request, "Give the group a name.")
        elif request.user.book_groups.filter(name__iexact=name).exists():
            messages.error(request, "You already have a group with that name.")
        else:
            BookGroup.objects.create(user=request.user, name=name)
            messages.success(request, f'Group "{name}" created.')
        return redirect("groups")
    return render(request, "tracker/groups.html", {"groups": request.user.book_groups.annotate(n=Count("entries"))})


@login_required
@require_POST
def group_rename(request, pk):
    group = get_object_or_404(BookGroup, pk=pk, user=request.user)
    name = clean_name(request.POST.get("name", ""))
    if not name:
        messages.error(request, "Give the group a name.")
    elif request.user.book_groups.filter(name__iexact=name).exclude(pk=pk).exists():
        messages.error(request, "You already have a group with that name.")
    else:
        group.name = name
        group.save()
        messages.success(request, "Group renamed.")
    return redirect("groups")


@login_required
@require_POST
def group_delete(request, pk):
    get_object_or_404(BookGroup, pk=pk, user=request.user).delete()
    messages.success(request, "Group deleted. Your books are still in your library.")
    return redirect("groups")


# ---- Community: books ---------------------------------------------------------

def community(request):
    q = request.GET.get("q", "").strip()
    sort = request.GET.get("sort", "top")
    books = books_with_stats()
    if q:
        books = books.filter(title__icontains=q)
    books = books.order_by(*SORTS.get(sort, SORTS["top"]))
    posts = list(
        Post.objects.select_related("author__profile")
        .prefetch_related(Prefetch("replies", queryset=Reply.objects.select_related("author__profile")))
        .annotate(n=Count("replies"))[:50]
    )
    return render(request, "tracker/community.html", {"books": books, "q": q, "sort": sort, "posts": posts})


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.select_related("created_by__profile"), pk=pk)
    reviews = book.reviews.select_related("user__profile")
    stats = book.reviews.aggregate(avg=Avg("rating"), count=Count("id"))
    dist = {r["rating"]: r["n"] for r in book.reviews.order_by().values("rating").annotate(n=Count("id"))}
    breakdown = [
        {"stars": s, "n": dist.get(s, 0), "pct": round(100 * dist.get(s, 0) / stats["count"]) if stats["count"] else 0}
        for s in range(5, 0, -1)
    ]
    my_review = my_entry = None
    if request.user.is_authenticated:
        my_review = book.reviews.filter(user=request.user).first()
        my_entry = book.entries.filter(user=request.user).first()
    return render(request, "tracker/book_detail.html", {
        "book": book, "reviews": reviews, "stats": stats, "breakdown": breakdown,
        "my_review": my_review, "my_entry": my_entry,
        "review_form": ReviewForm(instance=my_review) if my_review else ReviewForm(),
        "comment_form": CommentForm(),
        "comments": book.comments.select_related("user__profile"),
    })


@login_required
@require_POST
def rate(request, pk):
    book = get_object_or_404(Book, pk=pk)
    review = Review.objects.filter(book=book, user=request.user).first() or Review(book=book, user=request.user)
    form = ReviewForm(request.POST, instance=review)
    if form.is_valid():
        form.save()
        messages.success(request, "Your review is posted.")
    else:
        messages.error(request, "Pick a star rating to submit.")
    return redirect("book_detail", pk=pk)


@login_required
@require_POST
def review_delete(request, pk):
    Review.objects.filter(book_id=pk, user=request.user).delete()
    messages.success(request, "Your review was deleted.")
    return redirect("book_detail", pk=pk)


@login_required
@require_POST
def comment_add(request, pk):
    book = get_object_or_404(Book, pk=pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.book, comment.user = book, request.user
        comment.save()
    return redirect("book_detail", pk=pk)


@login_required
@require_POST
def comment_delete(request, pk):
    comment = get_object_or_404(Comment, pk=pk, user=request.user)
    book_pk = comment.book_id
    comment.delete()
    return redirect("book_detail", pk=book_pk)


# ---- Community: discussions ---------------------------------------------------

def to_post(pk):
    return redirect(f"{reverse('community')}#post-{pk}")


@login_required
@require_POST
def post_add(request):
    form = PostForm(request.POST)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        messages.success(request, "Discussion posted.")
        return to_post(post.pk)
    messages.error(request, "Add a topic and a message to start a discussion.")
    return redirect("community")


@login_required
@require_POST
def post_delete(request, pk):
    get_object_or_404(Post, pk=pk, author=request.user).delete()
    messages.success(request, "Discussion deleted.")
    return redirect("community")


@login_required
@require_POST
def reply_add(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = ReplyForm(request.POST)
    if form.is_valid():
        reply = form.save(commit=False)
        reply.post, reply.author = post, request.user
        reply.save()
    return to_post(pk)


@login_required
@require_POST
def reply_delete(request, pk):
    reply = get_object_or_404(Reply, pk=pk, author=request.user)
    post_pk = reply.post_id
    reply.delete()
    return to_post(post_pk)


# ---- Profiles -----------------------------------------------------------------

def profile(request, username):
    owner = get_object_or_404(User, username=username)
    prof = get_profile(owner)
    ratings = dict(owner.reviews.values_list("book_id", "rating"))
    entries = list(owner.entries.filter(is_public=True).select_related("book"))
    for e in entries:
        e.my_rating = ratings.get(e.book_id)
    rs = owner.reviews.aggregate(n=Count("id"), avg=Avg("rating"))
    return render(request, "tracker/profile.html", {
        "owner": owner, "prof": prof, "entries": entries,
        "stats": {"books": len(entries), "rated": rs["n"], "avg": rs["avg"]},
        "posts": owner.posts.annotate(n=Count("replies"))[:5],
        "post_count": owner.posts.count(),
    })


@login_required
def profile_edit(request):
    prof = get_profile(request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=prof)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile", username=request.user.username)
    return render(request, "tracker/profile_edit.html", {"form": form, "prof": prof})