"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/auth";
import { Heart, MessageCircle, Trash2, Send, ImagePlus, X, ChevronDown } from "lucide-react";
import Link from "next/link";

type Author = { id: number; name: string; username: string | null; preview: any };
type PostType = {
  id: number; caption: string | null; imageUrl: string | null;
  createdAt: string; likeCount: number; commentCount: number;
  liked: boolean; author: Author; companionPreview: any; companionName: string | null;
};
type CommentType = { id: number; body: string; createdAt: string; author: Author };

const API = process.env.NEXT_PUBLIC_API_URL;

function timeAgo(iso: string) {
  const s = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s/60)}m`;
  if (s < 86400) return `${Math.floor(s/3600)}h`;
  return `${Math.floor(s/86400)}d`;
}

// ── Post Card ────────────────────────────────────────────────────────────────
function PostCard({ post: init, currentUserId }: { post: PostType; currentUserId: number | null }) {
  const [post,     setPost]     = useState(init);
  const [comments, setComments] = useState<CommentType[]>([]);
  const [showComments, setShowComments] = useState(false);
  const [commentText, setCommentText]   = useState("");
  const [loadingComments, setLoadingComments] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function toggleLike() {
    if (!currentUserId) return;
    try {
      const res = await api(`/social/posts/${post.id}/like`, { method: "POST" });
      setPost(p => ({ ...p, liked: res.liked, likeCount: res.likeCount }));
    } catch {}
  }

  async function loadComments() {
    if (loadingComments) return;
    setLoadingComments(true);
    try {
      const res = await fetch(`${API}/social/posts/${post.id}/comments`);
      const data = await res.json();
      setComments(data.comments);
    } finally { setLoadingComments(false); }
  }

  async function toggleComments() {
    const next = !showComments;
    setShowComments(next);
    if (next && comments.length === 0) await loadComments();
  }

  async function submitComment() {
    if (!commentText.trim() || submitting) return;
    setSubmitting(true);
    try {
      const c = await api(`/social/posts/${post.id}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentText.trim() }),
      });
      setComments(prev => [...prev, c]);
      setPost(p => ({ ...p, commentCount: p.commentCount + 1 }));
      setCommentText("");
    } finally { setSubmitting(false); }
  }

  async function deleteComment(cid: number) {
    try {
      await api(`/social/posts/${post.id}/comments/${cid}`, { method: "DELETE" });
      setComments(prev => prev.filter(c => c.id !== cid));
      setPost(p => ({ ...p, commentCount: p.commentCount - 1 }));
    } catch {}
  }

  async function deletePost() {
    try {
      await api(`/social/posts/${post.id}`, { method: "DELETE" });
      setPost(p => ({ ...p, id: -1 })); // mark deleted
    } catch {}
  }

  if (post.id === -1) return null;

  return (
    <article className="border-2 border-[var(--border)] bg-[var(--bg-card)] shadow-theme">
      {/* Author row */}
      <div className="flex items-center justify-between gap-3 border-b-2 border-[var(--border)] px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="border-2 border-[var(--border)] bg-[#87ceeb] p-1 shadow-theme-sm shrink-0">
            <PixelAvatar preview={post.author.preview} state="idle" size="sm" />
          </div>
          <div>
            <Link href={post.author.username ? `/u/${post.author.username}` : "#"}
              className="font-pixel text-[9px] text-[var(--text)] hover:underline">
              {post.author.name}
            </Link>
            {post.author.username && (
              <p className="font-pixel text-[7px] text-[var(--text-mute)]">@{post.author.username}</p>
            )}
          </div>
          {post.companionName && (
            <span className="border border-[var(--border)] bg-[var(--amber)] px-1.5 py-0.5 font-pixel text-[7px]">
              {post.companionName}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className="font-pixel text-[7px] text-[var(--text-mute)]">{timeAgo(post.createdAt)}</span>
          {currentUserId === post.author.id && (
            <button onClick={deletePost}
              className="text-[var(--text-mute)] hover:text-[var(--coral)] transition-colors">
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Image */}
      {post.imageUrl && (
        <div className="border-b-2 border-[var(--border)]">
          <img src={`${API?.replace("/api", "")}${post.imageUrl}`}
            alt="post" className="w-full object-cover max-h-96 pixelated" />
        </div>
      )}

      {/* Caption */}
      {post.caption && (
        <div className="border-b-2 border-[var(--border)] px-4 py-3">
          <p className="text-sm leading-6 text-[var(--text)]">{post.caption}</p>
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-4 px-4 py-2">
        <button onClick={toggleLike}
          className={`flex items-center gap-1.5 font-pixel text-[8px] transition-colors ${
            post.liked ? "text-[var(--coral)]" : "text-[var(--text-mute)] hover:text-[var(--coral)]"
          }`}>
          <Heart className={`h-4 w-4 ${post.liked ? "fill-current" : ""}`} />
          {post.likeCount}
        </button>
        <button onClick={toggleComments}
          className="flex items-center gap-1.5 font-pixel text-[8px] text-[var(--text-mute)] hover:text-[var(--sky)] transition-colors">
          <MessageCircle className="h-4 w-4" />
          {post.commentCount}
        </button>
      </div>

      {/* Comments section */}
      {showComments && (
        <div className="border-t-2 border-[var(--border)]">
          {loadingComments ? (
            <p className="px-4 py-3 font-pixel text-[8px] text-[var(--text-mute)] animate-pulse">Loading...</p>
          ) : (
            <div className="max-h-56 overflow-y-auto">
              {comments.length === 0 && (
                <p className="px-4 py-3 font-pixel text-[8px] text-[var(--text-mute)]">No comments yet</p>
              )}
              {comments.map(cm => (
                <div key={cm.id} className="flex items-start gap-2 border-b border-[var(--border)] px-4 py-2">
                  <div className="shrink-0">
                    <span className="font-pixel text-[8px] text-[var(--mint)]">
                      {cm.author.username ? `@${cm.author.username}` : cm.author.name}
                    </span>
                  </div>
                  <p className="flex-1 text-sm text-[var(--text)]">{cm.body}</p>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-pixel text-[7px] text-[var(--text-mute)]">{timeAgo(cm.createdAt)}</span>
                    {currentUserId === cm.author.id && (
                      <button onClick={() => deleteComment(cm.id)}
                        className="text-[var(--text-mute)] hover:text-[var(--coral)]">
                        <X className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Comment input */}
          {currentUserId && (
            <div className="flex border-t-2 border-[var(--border)]">
              <input
                className="flex-1 bg-transparent px-4 py-2.5 text-sm text-[var(--text)] outline-none placeholder:text-[var(--text-mute)]"
                placeholder="Add a comment..."
                value={commentText}
                onChange={e => setCommentText(e.target.value)}
                onKeyDown={e => e.key === "Enter" && !e.shiftKey && submitComment()}
                maxLength={500}
              />
              <button onClick={submitComment} disabled={!commentText.trim() || submitting}
                className="border-l-2 border-[var(--border)] bg-[var(--mint)] px-3 disabled:opacity-40">
                <Send className="h-4 w-4 text-[var(--text)]" />
              </button>
            </div>
          )}
        </div>
      )}
    </article>
  );
}

// ── Create Post Modal ────────────────────────────────────────────────────────
function CreatePostModal({ onClose, onCreated, companions }: {
  onClose: () => void;
  onCreated: (p: PostType) => void;
  companions: { id: number; name: string }[];
}) {
  const [caption,     setCaption]     = useState("");
  const [imageB64,    setImageB64]    = useState<string | null>(null);
  const [imagePreview,setImagePreview]= useState<string | null>(null);
  const [companionId, setCompanionId] = useState<number | null>(null);
  const [submitting,  setSubmitting]  = useState(false);
  const [error,       setError]       = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  function handleImage(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 4 * 1024 * 1024) { setError("Image must be under 4MB"); return; }
    const reader = new FileReader();
    reader.onload = ev => {
      const result = ev.target?.result as string;
      setImagePreview(result);
      setImageB64(result.split(",")[1]);
    };
    reader.readAsDataURL(file);
  }

  async function submit() {
    if (!caption.trim() && !imageB64) { setError("Add a caption or image"); return; }
    setSubmitting(true); setError("");
    try {
      const post = await api("/social/posts", {
        method: "POST",
        body: JSON.stringify({ caption: caption.trim(), imageB64, companionId }),
      });
      onCreated(post);
      onClose();
    } catch (e: any) {
      setError(e.message || "Failed to post");
    } finally { setSubmitting(false); }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <div className="w-full max-w-lg border-2 border-[var(--border)] bg-[var(--bg-card)] shadow-theme">
        {/* Header */}
        <div className="flex items-center justify-between border-b-2 border-[var(--border)] px-5 py-4">
          <h2 className="font-pixel text-[10px] text-[var(--text)]">New Post</h2>
          <button onClick={onClose}><X className="h-5 w-5 text-[var(--text-mute)]" /></button>
        </div>

        <div className="p-5 space-y-4">
          {/* Caption */}
          <textarea
            className="w-full resize-none border-2 border-[var(--border)] bg-[var(--bg)] p-3 text-sm text-[var(--text)] outline-none placeholder:text-[var(--text-mute)] focus:border-[var(--mint)]"
            rows={3} maxLength={500} placeholder="What's your companion up to?"
            value={caption} onChange={e => setCaption(e.target.value)}
            autoFocus
          />

          {/* Image upload */}
          <div>
            <input ref={fileRef} type="file" accept="image/*"
              className="hidden" onChange={handleImage} />
            {imagePreview ? (
              <div className="relative border-2 border-[var(--border)]">
                <img src={imagePreview} alt="preview"
                  className="max-h-48 w-full object-cover pixelated" />
                <button onClick={() => { setImageB64(null); setImagePreview(null); }}
                  className="absolute right-2 top-2 border border-[var(--border)] bg-[var(--coral)] p-1">
                  <X className="h-3 w-3 text-white" />
                </button>
              </div>
            ) : (
              <button onClick={() => fileRef.current?.click()}
                className="press-crisp-sm flex w-full items-center justify-center gap-2 border-2 border-dashed border-[var(--border)] bg-[var(--bg)] py-5 text-[var(--text-mute)] hover:border-[var(--mint)] transition-colors">
                <ImagePlus className="h-5 w-5" />
                <span className="font-pixel text-[9px]">Add Photo</span>
              </button>
            )}
          </div>

          {/* Companion picker */}
          {companions.length > 0 && (
            <div>
              <label className="font-pixel text-[8px] text-[var(--text-mute)] mb-1 block">
                Tag companion (optional)
              </label>
              <select
                className="w-full border-2 border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-pixel text-[9px] text-[var(--text)] outline-none"
                value={companionId ?? ""}
                onChange={e => setCompanionId(e.target.value ? Number(e.target.value) : null)}>
                <option value="">None</option>
                {companions.map(c => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          )}

          {error && <p className="font-pixel text-[8px] text-[var(--coral)]">{error}</p>}
        </div>

        {/* Footer */}
        <div className="flex gap-3 border-t-2 border-[var(--border)] px-5 py-4">
          <button onClick={onClose}
            className="press-crisp flex-1 border-2 border-[var(--border)] bg-[var(--bg)] py-2.5 font-pixel text-[9px] text-[var(--text)] shadow-theme-sm">
            Cancel
          </button>
          <button onClick={submit} disabled={submitting}
            className="press-crisp flex-1 border-2 border-[var(--border)] bg-[var(--mint)] py-2.5 font-pixel text-[9px] text-[var(--text)] shadow-theme disabled:opacity-50">
            {submitting ? "Posting..." : "Post →"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Feed Page ─────────────────────────────────────────────────────────────────
export default function FeedPage() {
  const { user, ready } = useCurrentUser();
  const [posts,       setPosts]       = useState<PostType[]>([]);
  const [page,        setPage]        = useState(1);
  const [totalPages,  setTotalPages]  = useState(1);
  const [loading,     setLoading]     = useState(true);
  const [showCreate,  setShowCreate]  = useState(false);
  const [companions,  setCompanions]  = useState<{ id: number; name: string }[]>([]);

  async function loadFeed(p = 1, replace = false) {
    setLoading(true);
    try {
      const res = await fetch(`${API}/social/feed?page=${p}&per=12`);
      const data = await res.json();
      setPosts(prev => replace ? data.posts : [...prev, ...data.posts]);
      setTotalPages(data.pages);
      setPage(p);
    } finally { setLoading(false); }
  }

  useEffect(() => { loadFeed(1, true); }, []);

  // Load user's companions for post creation
  useEffect(() => {
    if (!ready || !user) return;
    api("/avatars").then((data: any) => {
      setCompanions((data.avatars || []).map((a: any) => ({ id: a.id, name: a.name })));
    }).catch(() => {});
  }, [ready, user]);

  return (
    <main className="min-h-screen bg-[var(--bg)]">
      <Header />

      <div className="mx-auto max-w-xl px-4 py-8">
        {/* Top bar */}
        <div className="mb-6 flex items-center justify-between">
          <h1 className="font-pixel text-sm text-[var(--text)]">Feed</h1>
          {user && (
            <button onClick={() => setShowCreate(true)}
              className="press-crisp border-2 border-[var(--border)] bg-[var(--mint)] px-4 py-2.5 font-pixel text-[9px] shadow-theme text-[var(--text)]">
              + New Post
            </button>
          )}
        </div>

        {/* Posts */}
        <div className="space-y-5">
          {posts.map(p => (
            <PostCard key={p.id} post={p} currentUserId={user?.id ?? null} />
          ))}
        </div>

        {loading && (
          <p className="mt-8 text-center font-pixel text-[8px] text-[var(--text-mute)] animate-pulse">
            Loading...
          </p>
        )}

        {!loading && posts.length === 0 && (
          <div className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-12 text-center shadow-theme">
            <p className="font-pixel text-2xl mb-4">🎮</p>
            <p className="font-pixel text-[9px] text-[var(--text-mute)]">No posts yet</p>
            {user && (
              <button onClick={() => setShowCreate(true)}
                className="press-crisp mt-4 border-2 border-[var(--border)] bg-[var(--mint)] px-4 py-2 font-pixel text-[8px] shadow-theme text-[var(--text)]">
                Be the first to post →
              </button>
            )}
          </div>
        )}

        {/* Load more */}
        {!loading && page < totalPages && (
          <div className="mt-6 flex justify-center">
            <button onClick={() => loadFeed(page + 1)}
              className="press-crisp flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--bg-card)] px-5 py-2.5 font-pixel text-[9px] shadow-theme text-[var(--text)]">
              Load more <ChevronDown className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {showCreate && (
        <CreatePostModal
          onClose={() => setShowCreate(false)}
          onCreated={post => setPosts(prev => [post, ...prev])}
          companions={companions}
        />
      )}
    </main>
  );
}
