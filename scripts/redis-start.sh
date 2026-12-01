#!/bin/sh
set -eu

password=$(cat /run/secrets/lifeconnect_redis_password)
case "$password" in
    ''|*[!A-Za-z0-9_-]*)
        echo 'The Redis password file must contain a URL-safe password' >&2
        exit 1
        ;;
esac
if [ "${#password}" -lt 20 ]; then
    echo 'The Redis password must be at least 20 characters' >&2
    exit 1
fi

config_dir=/run/lifeconnect-redis
config_file=$config_dir/redis.conf
umask 077
{
    printf '%s\n' 'protected-mode yes' 'dir /data' 'appendonly yes' 'appendfsync everysec' 'save ""'
    printf '%s\n' 'maxmemory 128mb' 'maxmemory-policy noeviction'
    printf 'requirepass %s\n' "$password"
} > "$config_file"
unset password
chown redis:redis "$config_dir" "$config_file"

# Reenter the official entrypoint so it prepares the data volume and drops to redis.
exec docker-entrypoint.sh redis-server "$config_file"
