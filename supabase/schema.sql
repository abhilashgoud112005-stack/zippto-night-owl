-- Run in Supabase SQL Editor. Supabase Auth stores credentials; this table stores a minimal profile.
-- Never add passwords, access tokens, or service-role keys to this table.

create table if not exists public.user_profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    email text not null,
    created_at timestamptz not null default now()
);

alter table public.user_profiles enable row level security;

create policy "Users can read their own profile"
on public.user_profiles for select
to authenticated
using (auth.uid() = id);

create or replace function public.create_zippto_user_profile()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    insert into public.user_profiles (id, email)
    values (new.id, coalesce(new.email, ''))
    on conflict (id) do update set email = excluded.email;
    return new;
end;
$$;

drop trigger if exists on_zippto_user_created on auth.users;
create trigger on_zippto_user_created
after insert on auth.users
for each row execute procedure public.create_zippto_user_profile();

-- Do not grant anon access. Authenticated profile reads are restricted by RLS above.
