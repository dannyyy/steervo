FROM mcr.microsoft.com/dotnet/aspnet:11.0-resolute-chiseled-extra@sha256:d593c0a912867bbc887bc558ac2dce9bee7d78a37d9be693bec77e45a8a00d33
WORKDIR /app
COPY --chown=1654:1654 .artifacts/publish/ ./
COPY --chown=1654:1654 deploy/container/keys/ /var/steervo/keys/
COPY --chown=1654:1654 deploy/container/documents/ /var/steervo/documents/
USER 1654:1654
ENV ASPNETCORE_HTTP_PORTS=8080 DataProtection__Path=/var/steervo/keys
EXPOSE 8080
ENTRYPOINT ["dotnet", "Steervo.Web.dll"]
