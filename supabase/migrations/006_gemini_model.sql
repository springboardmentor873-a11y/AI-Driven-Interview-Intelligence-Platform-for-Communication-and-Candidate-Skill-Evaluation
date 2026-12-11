-- Optional persistence update. The backend already maps legacy model names
-- to GEMINI_MODEL, so existing installations work before this is applied.
begin;
alter table public.platform_settings alter column model set default 'gemini-4-hydrogen';
update public.platform_settings set model = 'gemini-4-hydrogen'
where model not like 'gemini-%';
commit;
