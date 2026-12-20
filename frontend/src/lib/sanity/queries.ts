import { sanityClient } from './client';
import { groq } from 'next-sanity';

export interface SanityAuthor {
  name: string;
  image?: { asset: { _ref: string }; hotspot?: object };
}

export interface SanityPost {
  _id: string;
  title: string;
  slug: { current: string };
  excerpt: string;
  category: string;
  featured: boolean;
  readTime: string;
  publishedAt: string;
  coverImage?: { asset: { _ref: string }; hotspot?: object };
  author?: SanityAuthor;
}

export interface SanityPostFull extends SanityPost {
  body: object[];
}

const postsQuery = groq`
  *[_type == "post"] | order(publishedAt desc) {
    _id,
    title,
    slug,
    excerpt,
    category,
    featured,
    readTime,
    publishedAt,
    coverImage,
    author->{
      name,
      image
    }
  }
`;

const postBySlugQuery = groq`
  *[_type == "post" && slug.current == $slug][0] {
    _id,
    title,
    slug,
    excerpt,
    category,
    featured,
    readTime,
    publishedAt,
    coverImage,
    body,
    author->{
      name,
      image
    }
  }
`;

const slugsQuery = groq`
  *[_type == "post"] { "slug": slug.current }
`;

export async function getAllPosts(): Promise<SanityPost[]> {
  return sanityClient.fetch(postsQuery, {}, { cache: 'no-store' });
}

export async function getPostBySlug(slug: string): Promise<SanityPostFull | null> {
  return sanityClient.fetch(postBySlugQuery, { slug }, { cache: 'no-store' });
}

export async function getAllPostSlugs(): Promise<{ slug: string }[]> {
  return sanityClient.fetch(slugsQuery, {}, { cache: 'no-store' });
}