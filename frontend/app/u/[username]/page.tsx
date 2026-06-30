"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { Calendar, Star, Heart, MessageCircle, Grid, User } from "lucide-react";
import Link from "next/link";

const API = process.env.NEXT_PUBLIC_API_URL;

type Profile = {
  username: string; name: string; bio: string | null;
  companions: { id: number; name: string; preview: any }[];
  joinedAt: string;
};
type PostType = {
  id: number; caption: string | null; imageUrl: string | null;
  createdAt: string; likeCount: number; commentCount: number;
  liked: boolean; author: any; companionPreview: any; companionName: string | null;
};

function timeAgo(iso: string) {
  const s = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s/60)}m`;
  if (s < 86400) return `${Math.floor(s/3600)}h`;
  return `${Math.floor(s/86400)}d`;
}

export default function PublicProfilePage() {
  const { username } = useParams<{ username: string }>();
  const [profile,  setProfile]  = useState<Profile | null>(null);
  const [posts,    setPosts]     = useState<PostType[]>([]);
  const [tab,      setTab]       = useState<"companions" | "posts">("posts");
  const [loading,  setLoading]   = useState(true);
  const [notFound, setNotFound]  = useState(false);
  const [postPage, setPostPage]  = useState(1);
  const [postPages,setPostPages] = useState(1);

  useEffect(() => {
    fetch(`${API}/auth/u/${username}`)
      .then(r => {
        if (!r.ok) { setNotFound(true); return null; }
        return r.json();
      })
      .then(d => { if (d) setProfile(d); })
      .finally(() => setLoading(false));
  }, [username]);

  useEffect(() => {
    if (!profile) return;
    fetch(`${API}/social/users/${username}/posts?page=1&per=12`)
      .then(r => r.json())
      .then(d => { setPosts(d.posts); setPostPages(d.pages); });
  }, [profile]);

  async function loadMorePosts() {
    const next = postPage + 1;
    const res  = await fetch(`${API}/social/users/${username}/posts?page=${next}&per=12`);
    const data = await res.json();
    setPosts(prev => [...prev, ...data.posts]);
    setPostPage(next);
  }

  if (loading) return (
    <main className="min-h-screen bg-[var(--bg)]"><Header />
      <div className="flex justify-center py-40">
        <p className="font-pixel text-[9px] text-[var(--text-mute)] animate-pulse">Loading...</p>
      </div>
    </main>
  );

  if (notFound) return (
    <main className="min-h-screen bg-[var(--bg)]"><Header />
      <div className="flex flex-col items-center justify-center py-40 gap-4">
        <p className="font-pixel text-3xl">👻</p>
        <p className="font-pixel text-[9px] text-[var(--text-mute)]">@{username} not found or private</p>
      </div>
    </main>
  );

  return (
    <main className="min-h-screen bg-[var(--bg)]">
      <Header />
      <div className="mx-auto max-w-2xl px-4 py-10">

        {/* Profile card */}
        <div className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-6 shadow-theme mb-6">
          <div className="flex items-start gap-5">
            {/* Avatar */}
            <div className="border-2 border-[var(--border)] bg-[#87ceeb] p-2 shadow-theme-sm shrink-0">
              {profile!.companions[0] ? (
                <PixelAvatar preview={profile!.companions[0].preview} state="idle" size="lg" />
              ) : (
                <div className="h-14 w-14 flex items-center justify-center">
                  <User className="h-8 w-8 text-[var(--text-mute)]" />
                </div>
              )}
            </div>

            <div className="flex-1 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-pixel text-sm text-[var(--text)]">{profile!.name}</h1>
                <span className="border-2 border-[var(--border)] bg-[var(--amber)] px-2 py-0.5 font-pixel text-[8px]">
                  @{profile!.username}
                </span>
              </div>

              {profile!.bio && (
                <p className="mt-3 text-sm leading-6 text-[var(--text-mute)]">{profile!.bio}</p>
              )}

              <div className="mt-4 flex flex-wrap gap-4 font-pixel text-[8px] text-[var(--text-mute)]">
                <span className="flex items-center gap-1">
                  <Calendar className="h-3 w-3" />
                  Joined {new Date(profile!.joinedAt).getFullYear()}
                </span>
                <span className="flex items-center gap-1">
                  <Star className="h-3 w-3" />
                  {profile!.companions.length} companion{profile!.companions.length !== 1 ? "s" : ""}
                </span>
                <span className="flex items-center gap-1">
                  <Grid className="h-3 w-3" />
                  {posts.length} post{posts.length !== 1 ? "s" : ""}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-2 border-[var(--border)] mb-6">
          {(["posts", "companions"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={`flex-1 border-r last:border-r-0 border-[var(--border)] py-2.5 font-pixel text-[9px] transition-colors ${
                tab === t ? "bg-[var(--mint)] text-[var(--text)]" : "bg-[var(--bg-card)] text-[var(--text-mute)]"
              }`}>
              {t === "posts" ? "Posts" : "Companions"}
            </button>
          ))}
        </div>

        {/* Posts tab */}
        {tab === "posts" && (
          <div className="space-y-4">
            {posts.length === 0 && (
              <div className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-10 text-center shadow-theme">
                <p className="font-pixel text-[9px] text-[var(--text-mute)]">No posts yet</p>
              </div>
            )}
            {posts.map(post => (
              <article key={post.id}
                className="border-2 border-[var(--border)] bg-[var(--bg-card)] shadow-theme">
                {post.imageUrl && (
                  <img src={`${API?.replace("/api", "")}${post.imageUrl}`}
                    alt="post" className="w-full max-h-72 object-cover border-b-2 border-[var(--border)] pixelated" />
                )}
                <div className="p-4">
                  {post.caption && (
                    <p className="text-sm leading-6 text-[var(--text)] mb-3">{post.caption}</p>
                  )}
                  <div className="flex items-center gap-4 font-pixel text-[8px] text-[var(--text-mute)]">
                    <span className="flex items-center gap-1">
                      <Heart className="h-3.5 w-3.5" />{post.likeCount}
                    </span>
                    <span className="flex items-center gap-1">
                      <MessageCircle className="h-3.5 w-3.5" />{post.commentCount}
                    </span>
                    {post.companionName && (
                      <span className="border border-[var(--border)] bg-[var(--amber)] px-1.5 py-0.5">
                        {post.companionName}
                      </span>
                    )}
                    <span className="ml-auto">{timeAgo(post.createdAt)}</span>
                  </div>
                </div>
              </article>
            ))}
            {postPage < postPages && (
              <button onClick={loadMorePosts}
                className="press-crisp w-full border-2 border-[var(--border)] bg-[var(--bg-card)] py-2.5 font-pixel text-[9px] shadow-theme text-[var(--text)]">
                Load more
              </button>
            )}
          </div>
        )}

        {/* Companions tab */}
        {tab === "companions" && (
          <div className="grid gap-4 sm:grid-cols-2">
            {profile!.companions.length === 0 && (
              <div className="col-span-2 border-2 border-[var(--border)] bg-[var(--bg-card)] p-10 text-center shadow-theme">
                <p className="font-pixel text-[9px] text-[var(--text-mute)]">No companions yet</p>
              </div>
            )}
            {profile!.companions.map(comp => (
              <div key={comp.id}
                className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-4 shadow-theme">
                <div className="flex flex-col items-center gap-3">
                  <div className="border-2 border-[var(--border)] bg-[#87ceeb] p-2 shadow-theme-sm">
                    <PixelAvatar preview={comp.preview} state="idle" />
                  </div>
                  <p className="font-pixel text-[9px] text-[var(--text)]">{comp.name}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
