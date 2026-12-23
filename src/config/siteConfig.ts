/**
 * 站点全局配置。
 * 已有信息直接复用；未知的个人扩展字段先留空，后续按需填写即可自动展示。
 */

export interface NavLink {
	text: string;
	href: string;
}

export interface SiteProfile {
	/** 兴趣方向 */
	interest: string;
	/** 联系邮箱 */
	email: string;
	/** GitHub 主页地址 */
	github: string;
	/** GitHub 显示名 */
	githubLabel: string;
	/** 简短自述 */
	bio: string;
	/** 个人题字 / 座右铭（未知，留空不展示） */
	motto: string;
	/** 所在城市 / 坐标（未知，留空不展示） */
	location: string;
	/** 当前近况（未知，留空不展示） */
	status: string;
}

export interface SiteProject {
	name: string;
	description: string;
	href?: string;
	tag?: string;
}

export interface SiteConfig {
	title: string;
	subtitle: string;
	description: string;
	siteUrl: string;
	lang: string;
	author: string;
	postsPerPage: number;
	nav: readonly NavLink[];
	footer: readonly NavLink[];
	profile: SiteProfile;
	projects: readonly SiteProject[];
}

export const siteConfig: SiteConfig = {
	/** 站点标题，显示在导航栏与浏览器标签页 */
	title: "060147 的博客",

	/** 站点副标题 / 简介，显示在首页 */
	subtitle: "记录与分享",

	/** 站点描述，用于 SEO 与 RSS */
	description: "060147 的个人博客，记录与分享技术、学习与生活。",

	/** 站点最终访问地址（末尾不要带斜杠），用于生成绝对链接 */
	siteUrl: "https://060147.xyz",

	/** 默认语言 */
	lang: "zh-CN",

	/** 作者名 */
	author: "060147",

	/** 每页显示的文章数量 */
	postsPerPage: 10,

	/** 导航栏链接 */
	nav: [
		{ text: "首页", href: "/" },
		{ text: "归档", href: "/archive/" },
		{ text: "关于", href: "/about/" },
	],

	/** 页脚链接 */
	footer: [
		{ text: "RSS", href: "/rss.xml" },
		{ text: "GitHub", href: "https://github.com/baotnight" },
	],

	/** 复用自 about.md 与站点配置的已知信息，未知字段先留空 */
	profile: {
		interest: "编码",
		email: "zshrj180647@163.com",
		github: "https://github.com/baotnight",
		githubLabel: "baotnight",
		bio: "这里记录我在编码过程中的笔记、踩过的坑和一些想法。",
		motto: "",
		location: "",
		status: "",
	},

	/** 精选项目或作品（未知，暂留空；后续填写后将在首页自动呈现） */
	projects: [],
};
