create table if not exists public.review_cases (
    id uuid primary key,
    owner text not null,
    row_version integer not null check (row_version >= 0),
    payload jsonb not null
);

create index if not exists review_cases_owner_idx on public.review_cases(owner);
alter table public.review_cases enable row level security;
revoke all on public.review_cases from anon, authenticated;
grant select, insert, update on public.review_cases to service_role;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('review-documents', 'review-documents', false, 2000000, array['application/pdf'])
on conflict (id) do update set
    public = excluded.public,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;
