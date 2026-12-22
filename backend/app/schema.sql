create table if not exists users (
  id bigint generated always as identity primary key,
  email text not null unique,
  password_hash text not null,
  name text not null,
  role text not null default 'fan' check (role in ('fan','admin')),
  created_at timestamptz not null default now()
);

create table if not exists matches (
  id text primary key,
  team_a text not null,
  team_b text not null
);

create table if not exists balls (
  match_id text not null references matches(id),
  seq bigint not null,
  game int not null,
  innings int not null,
  over_no int not null,
  ball_no int not null,
  batter text not null,
  bowler text not null,
  runs_batter int not null default 0,
  extras int not null default 0,
  extra_type text,
  is_wicket boolean not null default false,
  commentary text,
  created_at timestamptz not null default now(),
  primary key (match_id, seq)
);

create table if not exists predictions (
  id bigint generated always as identity primary key,
  user_id bigint not null references users(id),
  match_id text not null references matches(id),
  game int not null,
  innings int not null,
  over_no int not null,
  bucket text not null check (bucket in ('0-5','6-10','11+')),
  points int,
  created_at timestamptz not null default now(),
  unique (user_id, match_id, game, innings, over_no)
);

create table if not exists chat_messages (
  id bigint generated always as identity primary key,
  match_id text not null references matches(id),
  user_id bigint not null references users(id),
  text text not null,
  created_at timestamptz not null default now()
);

insert into matches (id, team_a, team_b)
values ('demo', 'Hyderabad Hawks', 'Mumbai Mariners')
on conflict (id) do nothing;