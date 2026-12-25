package org.olcbox.app.vpn

/**
 * Fixed REST adapter. All I/O uses the existing app's normal network stack;
 * the injected bounded reader must reject redirects, non-200, duplicate JSON keys,
 * non-object root, over-size response *before buffering*, timeout, cancellation.
 * No DNS/protect/raw socket calls in this adapter. No unaudited download_url.
 */
internal fun interface ExternalBoundedJsonReader {
    fun getObject(url: String, maxBytes: Int): Map<String, Any?>
}
internal class YoutubeExternalGitHubRest(private val reader: ExternalBoundedJsonReader) : ExternalGitHubTransport {
    private fun Map<String, Any?>.string(name: String): String = this[name] as? String ?: error("Missing field")
    private fun Map<String, Any?>.boolean(name: String): Boolean = this[name] as? Boolean ?: error("Missing field")
    private fun Map<String, Any?>.integer(name: String): Int {
        val n = this[name]
        val v = when (n) {
            is Int -> n.toLong()
            is Long -> n
            else -> error("Invalid integer")
        }
        require(v in 0..Int.MAX_VALUE.toLong())
        return v.toInt()
    }
    private fun Map<String, Any?>.gitObject(): ExternalGitObject {
        @Suppress("UNCHECKED_CAST")
        val item = this["object"] as? Map<String, Any?> ?: error("Missing object")
        return ExternalGitObject(item.string("type"), item.string("sha"))
    }

    override fun latestStableRelease(): ExternalStableRelease {
        val json = reader.getObject(YoutubeExternalStrategySource.releaseUrl(), 131_072)
        return ExternalStableRelease(json.string("tag_name"), json.boolean("draft"), json.boolean("prerelease"))
    }
    override fun resolveTag(tag: String): ExternalGitRef {
        val json = reader.getObject(YoutubeExternalStrategySource.tagUrl(tag), 8_192)
        return ExternalGitRef(json.string("ref"), json.gitObject())
    }
    override fun annotatedTag(sha: String): ExternalGitObject =
        reader.getObject(YoutubeExternalStrategySource.annotatedTagUrl(sha), 16_384).gitObject()
    override fun readStrategyBlob(commitSha: String): ExternalGitContent {
        val json = reader.getObject(YoutubeExternalStrategySource.contentUrl(commitSha), 49_152)
        return ExternalGitContent(json.string("path"), json.string("type"), json.string("encoding"),
            json.integer("size"), json.string("sha"), json.string("content"))
    }
}
