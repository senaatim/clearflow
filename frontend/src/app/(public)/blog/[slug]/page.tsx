import { PortableText, PortableTextComponents } from '@portabletext/react';
import { createImageUrlBuilder } from '@sanity/image-url';
import { sanityClient } from '@/lib/sanity/client';
import { notFound } from 'next/navigation';
import type { Metadata } from 'next';
import { Inter } from 'next/font/google';

const inter = Inter({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700', '800'],
});

export const revalidate = 60;

// ------------------------------------------------------
// Sanity Image URL Builder (Fixed to use named export)
// ------------------------------------------------------

const builder = createImageUrlBuilder({
  projectId: process.env.NEXT_PUBLIC_SANITY_PROJECT_ID!,
  dataset: process.env.NEXT_PUBLIC_SANITY_DATASET || 'production',
});

function urlFor(source: any) {
  return builder.image(source);
}

// ------------------------------------------------------
// Types
// ------------------------------------------------------

interface SanityAuthor {
  name: string;
  image?: any;
  bio?: string;
}

interface Post {
  _id: string;
  title: string;
  slug: {
    current: string;
  };
  publishedAt: string;
  coverImage?: any;
  body: any[];
  excerpt?: string;
  category?: string;
  featured?: boolean;
  readTime?: string;
  author?: SanityAuthor;
}

// ------------------------------------------------------
// Queries
// ------------------------------------------------------

const POST_QUERY = `*[_type == "post" && slug.current == $slug][0] {
  _id,
  title,
  slug,
  publishedAt,
  coverImage,
  excerpt,
  category,
  featured,
  readTime,
  body,
  author->{
    name,
    image,
    bio
  }
}`;

const POST_SLUGS_QUERY = `*[_type == "post" && defined(slug.current)] {
  "slug": slug.current
}`;

// ------------------------------------------------------
// Data Fetching
// ------------------------------------------------------

async function getPost(slug: string): Promise<Post | null> {
  const post = await sanityClient.fetch<Post | null>(
    POST_QUERY,
    { slug },
    {
      next: {
        revalidate: 60,
      },
    }
  );

  return post;
}

// ------------------------------------------------------
// Static Params
// ------------------------------------------------------

export async function generateStaticParams() {
  const slugs: { slug: string }[] =
    await sanityClient.fetch(POST_SLUGS_QUERY);

  return slugs.map(({ slug }) => ({
    slug,
  }));
}

// ------------------------------------------------------
// Metadata
// ------------------------------------------------------

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;

  const post = await getPost(slug);

  if (!post) {
    return {
      title: 'Post not found',
    };
  }

  const coverImageUrl = post.coverImage
    ? urlFor(post.coverImage)
        .width(1200)
        .height(630)
        .fit('crop')
        .auto('format')
        .url()
    : undefined;

  return {
    title: post.title,
    description: post.excerpt || 'ClearFlow Insights',

    openGraph: {
      title: post.title,
      description: post.excerpt || 'ClearFlow Insights',
      type: 'article',
      publishedTime: post.publishedAt,

      ...(coverImageUrl
        ? {
            images: [
              {
                url: coverImageUrl,
                width: 1200,
                height: 630,
                alt: post.title,
              },
            ],
          }
        : {}),
    },
  };
}

// ------------------------------------------------------
// Portable Text Components
// ------------------------------------------------------

const ptComponents: PortableTextComponents = {
  types: {
    image: ({ value }) => {
      if (!value?.asset) {
        return null;
      }

      const imageUrl = urlFor(value)
        .width(800)
        .auto('format')
        .url();

      return (
        <img
          src={imageUrl}
          alt={value.alt || ' '}
          className="my-8 rounded-lg w-full h-auto"
        />
      );
    },
  },

  marks: {
    link: ({ children, value }) => {
      const href = value?.href || '';

      const isExternal = !href.startsWith('/');

      const rel = isExternal
        ? 'noreferrer noopener'
        : undefined;

      return (
        <a
          href={href}
          rel={rel}
          target={isExternal ? '_blank' : undefined}
          className="text-[#38BDF8] underline decoration-[#38BDF8]/30 underline-offset-2 hover:decoration-[#38BDF8]"
        >
          {children}
        </a>
      );
    },
  },

  block: {
    normal: ({ children }) => (
      <p className="first-of-type:first-letter:float-left first-of-type:first-letter:font-extrabold first-of-type:first-letter:text-[56px] first-of-type:first-letter:leading-[48px] first-of-type:first-letter:pr-3 first-of-type:first-letter:pt-1 first-of-type:first-letter:text-[#38BDF8]">
        {children}
      </p>
    ),

    h2: ({ children }) => (
      <h2 className="font-bold text-2xl mt-12 mb-4 text-white">
        {children}
      </h2>
    ),

    h3: ({ children }) => (
      <h3 className="font-semibold text-xl mt-10 mb-3 text-white">
        {children}
      </h3>
    ),

    blockquote: ({ children }) => (
      <blockquote className="my-8 border-l-2 border-[#38BDF8] pl-6 italic text-xl text-slate-300">
        {children}
      </blockquote>
    ),
  },
};

// ------------------------------------------------------
// Page
// ------------------------------------------------------

export default async function BlogPostPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;

  const post = await getPost(slug);

  if (!post) {
    notFound();
  }

  const formattedDate = post.publishedAt
    ? new Date(post.publishedAt).toLocaleDateString('en-NG', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : null;

  // ----------------------------------------------------
  // Author Image
  // ----------------------------------------------------

  const authorImageUrl = post.author?.image
    ? urlFor(post.author.image)
        .width(100)
        .height(100)
        .fit('crop')
        .auto('format')
        .url()
    : null;

  // ----------------------------------------------------
  // Cover Image
  // ----------------------------------------------------

  const coverImageUrl = post.coverImage
    ? urlFor(post.coverImage)
        .width(1600)
        .height(900)
        .fit('crop')
        .auto('format')
        .url()
    : null;

  return (
    <div
      className={`${inter.className} min-h-screen bg-[#080B14] relative`}
    >
      {/* Ambient Glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-0 left-1/2 -translate-x-1/2 w-[900px] h-[500px] rounded-full opacity-20 blur-[120px]"
        style={{
          background:
            'radial-gradient(circle, #38BDF8 0%, transparent 70%)',
        }}
      />

      <article className="relative pb-24">

        {/* ------------------------------------------------
            Header
        ------------------------------------------------ */}

        <header className="max-w-[680px] mx-auto px-6 pt-20 pb-10 text-center">

          {/* Category */}
          <span className="inline-flex items-center gap-2 rounded-full border border-[#38BDF8]/30 bg-[#38BDF8]/10 px-4 py-1.5 text-sm font-medium text-[#38BDF8] mb-6">
            {post.category || 'Blog'}
          </span>

          {/* Title */}
          <h1 className="text-4xl sm:text-5xl font-extrabold leading-[1.1] tracking-tight text-white mb-6">
            {post.title}
          </h1>

          {/* Divider */}
          <div className="mx-auto mb-6 h-px w-16 bg-[#38BDF8]" />

          {/* Author + Date */}
          <div className="flex items-center justify-center gap-3 text-sm text-slate-400">

            {/* Author Image */}
            {authorImageUrl && (
              <img
                src={authorImageUrl}
                alt={post.author?.name || 'Author'}
                className="w-9 h-9 rounded-full object-cover border border-white/10"
              />
            )}

            {/* Author Name */}
            {post.author?.name && (
              <span className="font-medium text-slate-200">
                {post.author.name}
              </span>
            )}

            {/* Separator */}
            {post.author?.name && formattedDate && (
              <span aria-hidden="true">
                &middot;
              </span>
            )}

            {/* Date */}
            {formattedDate && (
              <time dateTime={post.publishedAt}>
                {formattedDate}
              </time>
            )}

          </div>

          {/* Read Time */}
          {post.readTime && (
            <div className="mt-3 text-xs text-slate-500">
              {post.readTime}
            </div>
          )}

        </header>

        {/* ------------------------------------------------
            Cover Image
        ------------------------------------------------ */}

        {coverImageUrl && (
          <div className="max-w-[880px] mx-auto px-6 mb-14">
            <img
              src={coverImageUrl}
              alt={post.title}
              className="w-full h-auto rounded-xl border border-white/10"
            />
          </div>
        )}

        {/* ------------------------------------------------
            Article Body
        ------------------------------------------------ */}

        <div className="max-w-[680px] mx-auto px-6">

          <div className="text-[19px] leading-[1.75] text-slate-300 [&_p]:mb-6 [&_img]:my-8 [&_img]:w-full [&_img]:h-auto [&_img]:rounded-xl [&_img]:border [&_img]:border-white/10">

            <PortableText
              value={post.body || []}
              components={ptComponents}
            />

          </div>

        </div>

      </article>
    </div>
  );
}